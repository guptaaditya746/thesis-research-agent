"""Export the story bundle: static JSON for the presentation screens. No model call.

    python3 experiments/research-eval/export_story.py            # writes frontend/public/story/

The contract (every file, every field) is frontend/public/story/SCHEMA.md; the same as types is
frontend/src/pages/story/bundle.ts. Hand-kept input: experiments/research-eval/caveats.json.

Sources: data/dataset/webis100/*/paper.md, data/seed/webis100/{world.json, facts.jsonl, grow-report.json},
the question and gold files of each set, runs/research/<set>/run<k>/ (arm outputs and scores.json),
runs/research/audit/audit.json and the hidden-row result folders. Spans are Python offsets in the sources and
JavaScript offsets (UTF-16 units) in the bundle. The export stops with an error when something does not fit:
a fact span that does not cut the fact's text, a score file that does not match its outputs, a caveat that names
something that does not exist.

`paper_object()` is pure (no file read) so that the backend can build the same object for a paper written live.
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import mean

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "frontend/public/story"
SEED, DATA = REPO / "data/seed/webis100", REPO / "data/dataset/webis100"
Q = "data/seed/webis100/questions"
SETS = [  # a set whose files do not exist yet is skipped with a printed note
    {"name": "dev2", "runs": "runs/research/dev2", "questions": f"{Q}/dev.questions.jsonl", "gold": f"{Q}/dev.gold.json"},
    {"name": "test", "runs": "runs/research/test", "questions": f"{Q}/test.questions.jsonl", "gold": f"{Q}/test.gold.json"},
]
AUDIT = "runs/research/audit/audit.json"
HIDDEN_ROW = [("cut", "runs/research/controlled"), ("silent", "runs/research/controlled-silent")]
CAVEATS = REPO / "experiments/research-eval/caveats.json"
ARMS = {"N": "agent with checked evidence", "F": "agent, free answer", "S": "one call, free answer",
        "N1": "one call with checks", "A-own": "minimal baseline", "L": "compiler-lite"}
OUTCOMES = {"fsc": "right and supported", "right_unsupported": "right, evidence missing", "right_unflagged": "right, needed note missing",
            "wrong": "wrong", "wrong+q": "wrong, with a note", "unsupported": "gave a value where there is none",
            "abstained": "said there is none, but there is", "abstained_ok": "said there is none (allowed)",
            "gave_up": "ran out of turns", "error": "crashed"}
STAGES = {"gold": "gold answer facts", "written": "written in a paper", "shown": "shown to the agent",
          "considered": "considered by the agent", "cited": "cited as evidence", "right": "answer right"}
FACT_FIELDS = ("id", "kind", "about", "measure", "on", "setting", "value", "shown", "unit", "printed", "where", "spans")


# ------------------------------------------------------------------------------------------ small helpers

def module(name: str, path: Path):
    """A repo file as a module (registered, so its dataclasses work)."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def read(path: str | Path):
    return json.loads((REPO / path).read_text(encoding="utf-8"))


def date(path: str | Path) -> str:
    return datetime.fromtimestamp((REPO / path).stat().st_mtime).isoformat(timespec="minutes")


def write(out: Path, name: str, obj) -> None:
    dest = out / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def js_offsets(text: str) -> list[int]:
    """Python offset (code points) -> JavaScript offset (UTF-16 units), for every position of `text`."""
    at = [0]
    for ch in text:
        at.append(at[-1] + (2 if ord(ch) > 0xFFFF else 1))
    return at


def js_slice(text: str, start: int, end: int) -> str:
    """What `text.slice(start, end)` gives in JavaScript."""
    return text.encode("utf-16-le")[2 * start:2 * end].decode("utf-16-le")


def to_js(x, maps: dict[str, list[int]]):
    """A copy of an arm output in which every {paper, start, end} (and the baseline's _paper/_anchor) has JS offsets."""
    if isinstance(x, list):
        return [to_js(v, maps) for v in x]
    if not isinstance(x, dict):
        return x
    o = {k: to_js(v, maps) for k, v in x.items()}
    if isinstance(o.get("paper"), str) and type(o.get("start")) is int and type(o.get("end")) is int:
        o["start"], o["end"] = maps[o["paper"]][o["start"]], maps[o["paper"]][o["end"]]
    if o.get("_anchor") and o.get("_paper") in maps:
        o["_anchor"] = [maps[o["_paper"]][i] for i in o["_anchor"]]
    return o


# ------------------------------------------------------------------------------------------ one paper

def paper_object(paper_id: str, text: str, facts: list[dict], world: dict, writer_log: list[dict] | None) -> dict:
    """The content of papers/<P>.json, from raw pieces. Pure: no file is read.

    paper_id    "P23"
    text        the paper exactly as written (paper.md)
    facts       this paper's records as in facts.jsonl (spans in Python offsets)
    world       as world.json: {"papers": {id: ...}, "tables": {id: ...}, "figures": {id: ...}}; a paper that is
                not in world["papers"] comes out with "grown": false
    writer_log  as grow-report.json logs[paper_id] (a list of steps), or None
    Raises ValueError when a fact span does not cut the fact's shown text out of `text`.
    """
    at = js_offsets(text)
    out_facts = []
    for f in facts:
        spans = [[at[a], at[b]] for a, b in f["spans"]]
        for (a, b), (ja, jb) in zip(f["spans"], spans, strict=True):
            if text[a:b] != f["shown"] or js_slice(text, ja, jb) != f["shown"]:
                raise ValueError(f"{paper_id} {f['id']}: span [{a}, {b}] cuts {text[a:b]!r}, not {f['shown']!r}")
        if f["printed"] != bool(spans):
            raise ValueError(f"{paper_id} {f['id']}: printed is {f['printed']} but it has {len(spans)} span(s)")
        out_facts.append({**{k: f[k] for k in FACT_FIELDS}, "spans": spans})
    w = world["papers"].get(paper_id)
    return {
        "id": paper_id, "title": w["title"] if w else text.split("\n", 1)[0].lstrip("# ").strip(), "grown": w is not None,
        **{k: w[k] if w else None for k in ("type", "line", "year", "venue")}, "authors": w["authors"] if w else [],
        "text": text, "facts": out_facts,
        "tables": [t for t in world["tables"].values() if t["paper"] == paper_id],
        "figures": [g for g in world["figures"].values() if g["paper"] == paper_id],
        "writer_log": None if writer_log is None else {
            "words": len(text.split()), "steps": writer_log, "fallback_sections": [s for step in writer_log for s in step["fallback"]]},
    }


# ------------------------------------------------------------------------------------------ what an arm pointed at

class Reader:
    """The structure reader of the agent, used to turn object ids (P23/T2, P23/p14, P24/T2/r8) into places."""

    def __init__(self, texts: dict[str, str]) -> None:
        self.texts, self.docs = texts, {}
        self.structure = module("story_structure", REPO / "backend/evqa/research/structure.py")

    def obj(self, oid: str):
        pid = oid.split("/")[0]
        if pid not in self.docs:
            self.docs[pid] = self.structure.read_paper(pid, self.texts[pid])
        return self.docs[pid].objects[oid]

    def places(self, oid: str) -> list[tuple[int, int]]:
        """Where an object of `seen` stands (a continued table has one place per block)."""
        o = self.obj(oid)
        return list(o.spans) if isinstance(o, self.structure.Table) else [(o.start, o.end)]

    def ref(self, ref: str) -> tuple[str, int, int]:
        """(paper, start, end) of a cell P4/T2/r3c2, a row P4/T2/r3 (also r3x2) or a number in a paragraph P4/p17#2."""
        m = re.match(r"^([^/]+/T\w+)/(r\d+)(?:c(\d+))?", ref)
        if m:
            row = next(r for r in self.obj(m.group(1)).rows if r.id == m.group(2))
            part = row.cells[int(m.group(3)) - 1] if m.group(3) and not row.broken else row
            return ref.split("/")[0], part.start, part.end
        oid, k = re.match(r"^([^/]+/p\d+)#(\d+)$", ref).groups()
        v = self.obj(oid).numbers[int(k) - 1]
        return ref.split("/")[0], v.start, v.end


def shown(output: dict, reader: Reader) -> list[dict]:
    return [{"id": oid, "paper": oid.split("/")[0], "start": a, "end": b} for oid in output.get("seen", []) for a, b in reader.places(oid)]


def inside(fact: dict, spans: list[dict]) -> bool:
    return any(s["paper"] == fact["paper"] and s["start"] <= a and b <= s["end"] for s in spans for a, b in fact["spans"])


# ------------------------------------------------------------------------------------------ funnel (optional part)

def funnel(gold: dict, facts: dict, runs: dict, reader: Reader) -> dict:
    """Arm N: how far each gold answer fact got. Kept apart so it can change or go without touching the rest.
    `runs`: run -> {"scores": scores.json, "folder": Path}. Everything here is in Python offsets. Left out:
    questions without a gold answer fact, and descriptive questions (kind "points"), which the scorer judges by
    words, not by facts. Of several accepted fact sets (`alternatives`) the one the agent got furthest with counts."""
    out = {"arm": "N", "stages": [{"key": k, "label": v} for k, v in STAGES.items()], "runs": {}}
    for run, r in runs.items():
        rows, counts = [], Counter()
        for qid, g in gold.items():
            if not g["answer_facts"] or g["kind"] == "points":
                continue
            o = read(r["folder"] / "N" / f"{qid}.json")
            res = o.get("result") or {}
            stage = {
                "shown": shown(o, reader),
                "considered": [x for k in ("used", "considered", "closest") for x in res.get(k) or []]
                + [dict(zip(("paper", "start", "end"), reader.ref(x.get("ref") or x["row"]), strict=True))
                   for k in ("dismissed", "set_aside", "unresolved") for x in res.get(k) or []],
                "cited": [e for e in o["evidence"] if not e.get("whole_table")],
            }
            right = r["scores"]["arms"]["N"]["questions"][qid]["right"]
            sets = [[{"qid": qid, "fact": f, "paper": facts[f]["paper"], "written": facts[f]["printed"],
                      **{k: inside(facts[f], v) for k, v in stage.items()}, "right": right} for f in alt]
                    for alt in g.get("alternatives") or [g["answer_facts"]]]
            rows += max(sets, key=lambda s: [f(x[k] for x in s) for f in (all, sum) for k in ("cited", "considered", "shown")])
        for x in rows:
            ok = True
            counts["gold"] += 1
            for k in list(STAGES)[1:]:
                ok = ok and x[k]
                counts[k] += ok
        n = len({x["qid"] for x in rows})
        out["runs"][run] = {"questions": n, "left_out": len(gold) - n, "counts": {k: counts[k] for k in STAGES}, "facts": rows}
    return out


# ------------------------------------------------------------------------------------------ sets, scores, audit

def spread(values: list[float]) -> dict:
    return {"mean": round(mean(values), 2), "min": min(values), "max": max(values)}


def summary(scores: dict[str, dict], order: list[str], types: dict) -> dict:
    out = {}
    for arm in sorted({a for s in scores.values() for a in s["arms"]}):
        runs = [r for r, s in scores.items() if arm in s["arms"]]
        per = [scores[r]["arms"][arm] for r in runs]
        out[arm] = {"runs": runs,
                    "outcomes": {o: spread([p["outcomes"].get(o, 0) for p in per]) for o in order},
                    "by_type": {t: {o: spread([p["by_type"].get(t, {}).get(o, 0) for p in per]) for o in order} for t in types},
                    "cost": {**{k: spread([p["cost"][k] for p in per]) for k in ("calls", "hits", "tin", "tout")},
                             "median_seconds": spread([p["median_seconds"] for p in per])}}
    return out


def scored_runs(cfg: dict) -> list[Path]:
    return sorted((d for d in (REPO / cfg["runs"]).glob("run*") if (d / "scores.json").is_file()), key=lambda d: int(d.name[3:]))


def missing(cfg: dict) -> list[str]:
    """What a set still lacks (empty = it can be exported)."""
    return [p for p in (cfg["questions"], cfg["gold"]) if not (REPO / p).is_file()] + ([] if scored_runs(cfg) else [cfg["runs"] + "/run*/scores.json"])


def export_set(cfg: dict, out: Path, facts: dict, texts: dict, maps: dict, reader: Reader, score) -> dict:
    """Writes questions/<set>/ and scores/<set>.json; returns the set's entry for index.json."""
    name, folders = cfg["name"], scored_runs(cfg)
    gold = read(cfg["gold"])
    questions = [json.loads(x) for x in (REPO / cfg["questions"]).read_text(encoding="utf-8").splitlines() if x.strip()]
    if [q["qid"] for q in questions] != list(gold) or any(q["question"] != gold[q["qid"]]["question"] for q in questions):
        raise ValueError(f"set {name}: the question file and the gold file do not hold the same questions")
    for qid, g in gold.items():
        for fid, f in g["facts"].items():
            if (f["paper"], f["spans"], f["shown"]) != (facts[fid]["paper"], facts[fid]["spans"], facts[fid]["shown"]):
                raise ValueError(f"set {name} {qid}: gold fact {fid} is not the fact of facts.jsonl")
    runs = {d.name: {"folder": d, "scores": read(d / "scores.json")} for d in folders}
    types = dict(Counter(g["type"] for g in gold.values()))
    rows = []
    for qid, g in gold.items():
        papers = sorted({f["paper"] for f in g["facts"].values()} | set((g.get("scope") or {}).get("papers", [])), key=lambda p: int(p[1:]))
        rows.append({"qid": qid, "question": g["question"], "type": g["type"], "family": g["family"], "kind": g["kind"], "papers": papers})
        per_run: dict = {}
        for run, r in runs.items():
            for arm, a in r["scores"]["arms"].items():
                path = r["folder"] / arm / f"{qid}.json"
                n = score.norm(arm, path)                      # the arm's answer as the scorer reads it
                row = a["questions"][qid]
                if (n["values"], n["names"]) != (row["values"], row["names"]):
                    raise ValueError(f"{path}: scores.json holds another answer than this file; run score.py again")
                output = read(path) if path.is_file() else None
                for u in ((output or {}).get("result") or {}).get("used", []) if arm[0] in "NSF" else []:
                    if u.get("part") == "value" and texts[u["paper"]][u["start"]:u["end"]].replace("−", "-") != u["shown"]:
                        raise ValueError(f"{path}: {u['ref']} does not point at {u['shown']!r}; the run is from another corpus")
                entry = {"output": to_js(output, maps), "score": row,
                         "cited": to_js([{k: e[k] for k in ("paper", "start", "end")} for e in n["evidence"]], maps),
                         "considered": to_js([{k: e[k] for k in ("paper", "start", "end")} for e in n["considered"]], maps)}
                if output and "seen" in output:
                    entry["shown"] = to_js(shown(output, reader), maps)
                per_run.setdefault(run, {})[arm] = entry
        g_js = {**g, "facts": {fid: {**f, "spans": [[maps[f["paper"]][a], maps[f["paper"]][b]] for a, b in f["spans"]]} for fid, f in g["facts"].items()}}
        write(out, f"questions/{name}/{qid}.json", {**rows[-1], "set": name, "gold": g_js, "runs": per_run})
    for run, r in runs.items():
        s = r["scores"]
        s["gold"] = cfg["gold"]
        if s["questions"] != len(gold) or any(set(a["questions"]) != set(gold) for a in s["arms"].values()):
            raise ValueError(f"set {name} {run}: scores.json was not made with {cfg['gold']}")
        for arm, a in s["arms"].items():
            if a["outcomes"] != dict(Counter(q["outcome"] for q in a["questions"].values())):
                raise ValueError(f"set {name} {run} {arm}: the outcome counts are not the sum of the question rows")
    scores = {r: x["scores"] for r, x in runs.items()}
    write(out, f"scores/{name}.json", {
        "set": name, "questions": len(gold), "gold_file": cfg["gold"], "outcome_order": score.ORDER, "types": types,
        "runs": scores, "summary": summary(scores, score.ORDER, types),
        "funnel": funnel(gold, facts, {r: x for r, x in runs.items() if "N" in x["scores"]["arms"]}, reader)})
    return {"name": name, "questions_file": cfg["questions"], "gold_file": cfg["gold"],
            "runs": [{"run": r, "folder": f"{cfg['runs']}/{r}", "arms": sorted(x["scores"]["arms"]), "scored": date(x["folder"] / "scores.json")}
                     for r, x in runs.items()],
            "arms": sorted({a for x in runs.values() for a in x["scores"]["arms"]}), "types": types, "questions": rows}


def audit(world: dict, facts: dict) -> dict:
    a = read(AUDIT)
    in_tables = sum(1 for f in facts.values() if "table" in f["where"] and f["printed"])
    if a["tables"] != len(world["tables"]):
        raise ValueError(f"{AUDIT}: made for {a['tables']} tables, the world has {len(world['tables'])}; run audit.py again")
    readers = {}
    for name, r in a["readers"].items():
        if sum(r["cells"].values()) + sum(r["cells_in_damaged_rows"].values()) != in_tables:
            raise ValueError(f"{AUDIT}: reader {name} judged another number of cells than facts.jsonl has in tables ({in_tables})")
        readers[name] = {"cells": r["cells"], "cells_in_damaged_rows": r["cells_in_damaged_rows"], "tables": r["tables"],
                         "features": [{"feature": k, **{v: c.get(v, 0) for v in ("correct", "flagged", "silent")}} for k, c in r["by_feature"].items()],
                         "reasons": [{"reason": k, "n": n} for k, n in r["reasons"].items()]}
    variants, notes = [], []
    for name, folder in HIDDEN_ROW:
        if not (REPO / folder / "scores.json").is_file():
            notes.append(f"{folder}: no result")
            continue
        old = [(fid, f) for g in read(f"{folder}/gold.json").values() for fid, f in g["facts"].items()]
        stale = sum(1 for fid, f in old if fid not in facts or (f["paper"], f["spans"], f["shown"]) != (facts[fid]["paper"], facts[fid]["spans"], facts[fid]["shown"]))
        if stale:
            notes.append(f"{folder}: results are from an older corpus ({stale} of {len(old)} gold facts differ from facts.jsonl)")
            continue
        scores = read(f"{folder}/scores.json")
        scores["gold"] = f"{folder}/gold.json"
        variants.append({"name": name, "folder": folder, "date": date(f"{folder}/scores.json"), "questions": scores["questions"],
                         "picked": read(f"{folder}/picked.json"), "scores": scores})
    return {"reader_audit": {"source": AUDIT, "date": date(AUDIT), "tables": a["tables"], "readers": readers},
            "hidden_row": {"status": "run" if variants else "not run yet", "note": "; ".join(notes), "variants": variants}}


def caveats(sets: list[dict], papers: set[str]) -> list[dict]:
    """caveats.json, checked: a caveat may only name arms, sets, questions and papers that exist."""
    items = json.loads(CAVEATS.read_text(encoding="utf-8"))
    qids = {f"{s['name']}/{q['qid']}" for s in sets for q in s["questions"]}
    known = {"screens": set(range(1, 9)), "arms": set(ARMS), "sets": {s["name"] for s in SETS}, "qids": qids, "papers": papers}
    for c in items:
        if set(c) != {"id", "text", "status", *known} or c["status"] not in ("open", "being fixed", "fixed"):
            raise ValueError(f"caveat {c.get('id')}: fields must be id, text, status (open | being fixed | fixed), {', '.join(known)}")
        for field, ok in known.items():
            if set(c[field]) - ok:
                raise ValueError(f"caveat {c['id']}: {field} names {sorted(set(c[field]) - ok)}, which does not exist")
    if len({c["id"] for c in items}) != len(items):
        raise ValueError("caveats.json: an id is used twice")
    return items


# ------------------------------------------------------------------------------------------ the export

def export(out: Path = OUT) -> dict:
    world, report = read(SEED / "world.json"), read(SEED / "grow-report.json")
    facts = {f["id"]: f for f in map(json.loads, (SEED / "facts.jsonl").read_text(encoding="utf-8").splitlines())}
    texts = {p.parent.name: p.read_text(encoding="utf-8") for p in sorted(DATA.glob("*/paper.md"), key=lambda p: int(p.parent.name[1:]))}
    maps = {p: js_offsets(t) for p, t in texts.items()}
    reader = Reader(texts)
    score = module("story_score", REPO / "experiments/research-eval/score.py")
    for sub in ("papers", "questions", "scores"):
        shutil.rmtree(out / sub, ignore_errors=True)

    paper_rows = []
    for pid, text in texts.items():
        p = paper_object(pid, text, [f for f in facts.values() if f["paper"] == pid], world, report["logs"].get(pid))
        write(out, f"papers/{pid}.json", p)
        paper_rows.append({**{k: p[k] for k in ("id", "title", "grown", "type", "line", "year", "venue")}, "facts": len(p["facts"]),
                           "tables": len(p["tables"]), "words": p["writer_log"]["words"] if p["writer_log"] else None})
    if {f["paper"] for f in facts.values()} - set(texts) or set(world["papers"]) - set(texts):
        raise ValueError("facts.jsonl or world.json names a paper that has no paper.md")

    for cfg in SETS:
        if missing(cfg):
            print(f"set {cfg['name']}: skipped, not there yet: {', '.join(missing(cfg))}")
    done = [export_set(cfg, out, facts, texts, maps, reader, score) for cfg in SETS if not missing(cfg)]
    for s in done:
        if set(s["arms"]) - set(ARMS):
            raise ValueError(f"set {s['name']}: arm(s) {sorted(set(s['arms']) - set(ARMS))} have no label in ARMS")
    write(out, "audit.json", audit(world, facts))

    def count(n: int, source: str | Path) -> dict:
        return {"n": n, "source": str(Path(REPO / source).relative_to(REPO)), "date": date(source)}

    newest = max(DATA.glob("*/paper.md"), key=lambda p: p.stat().st_mtime)
    index = {
        "generated": datetime.now().isoformat(timespec="minutes"), "offsets": "utf16",
        "corpus": {"name": DATA.name, **{k: world[k] for k in ("writer", "prompts", "seed")}},
        "counts": {"papers": {**count(len(texts), newest), "source": str(DATA.relative_to(REPO))},
                   "papers_grown": count(len(world["papers"]), SEED / "world.json"), "lines": count(len(world["lines"]), SEED / "world.json"),
                   "facts": count(len(facts), SEED / "facts.jsonl"),
                   "facts_printed": count(sum(f["printed"] for f in facts.values()), SEED / "facts.jsonl"),
                   "tables": count(len(world["tables"]), SEED / "world.json"), "figures": count(len(world["figures"]), SEED / "world.json"),
                   "questions": {s["name"]: count(len(s["questions"]), s["questions_file"]) for s in done}},
        "lines": world["lines"], "papers": paper_rows, "sets": done,
        "skipped_sets": [{"name": cfg["name"], "missing": missing(cfg)} for cfg in SETS if missing(cfg)],
        "arm_labels": ARMS, "outcomes": [{"key": k, "label": OUTCOMES[k]} for k in score.ORDER],
        "caveats": caveats(done, set(texts)),
    }
    write(out, "index.json", index)
    return index


if __name__ == "__main__":
    index = export()
    files = [p for p in OUT.rglob("*") if p.is_file()]
    print(f"wrote {OUT.relative_to(REPO)}: {len(files)} files, {sum(p.stat().st_size for p in files) / 1e6:.1f} MB; "
          f"{len(index['papers'])} papers, sets: " + ", ".join(f"{s['name']} ({len(s['questions'])} questions, {len(s['runs'])} run(s))" for s in index["sets"]))
