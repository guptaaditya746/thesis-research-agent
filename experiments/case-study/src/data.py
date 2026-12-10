"""Everything the case study reads, loaded once and checked. Read only: nothing under runs/ is changed.

    from data import D            # D.papers, D.study, D.ledger, D.gold, D.marks[paper], D.problems ...

Sources (collection runs/kgbench/heldout_H05, evaluation runs/kgbench/heldout_eval/full):
  public/papers/*.md     the three papers, printed unaltered
  private/study.json     the plan ("world"): propositions K.., measurements V.., tables S.., links between papers
  private/ledger.json    evidence records E.. with exact start/end offsets, quote and paper hash
  private/gold.json      per question: reference answer, required points, qualifications, evidence sets
  N/answers, pqa/answers the raw answers of the two systems;  scores/H05.*.json the scorer output

Every position that is later drawn as a mark is verified here: text[start:end] must equal the recorded quote.
A mismatch is never repaired; it is collected in D.problems and printed in the PDF and on the console.

`blocks`, `_sentences`, `passages` are copied from services/paper-factory/src/paperfactory/kgbench/papers.py
(8b17a39) so that sentence borders and passage ids are the generator's own. They are checked against the ledger.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / "runs/kgbench/heldout_H05"
EVAL = ROOT / "runs/kgbench/heldout_eval"
CID = "H05"
LETTER = {"PaperA": "A", "PaperB": "B", "PaperC": "C"}
PICKED = ["Q06", "Q01", "Q05", "Q21"]          # the four questions printed in Part 5, in reading order

# ---------------------------------------------------------------- copied from paperfactory.kgbench.papers
NOTICE = "*Synthetic paper generated for benchmark research; not a real publication.*"
HEAD = re.compile(r"^#{2,}\s+(.+?)\s*$", re.M)
STOP = set("the and for are was were with that this from not but has have had its their into than then also "
           "which can may per each more most such these those over under between about using used use".split())
ABBR = {"e.g", "i.e", "al", "vs", "cf", "fig", "figs", "approx", "etc", "eq", "no", "resp", "ca", "sec", "dr", "mr", "ms"}
_END = re.compile(r"[.!?][\"'”’)\]]*(?:\*\*|\*)?(?=\s+[\"'“‘(\[*_]*[A-Z0-9])")
_LIST = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def _split_refs(md: str) -> tuple[str, str]:
    ms = [m for m in HEAD.finditer(md) if re.sub(r"^[\d.]+\s*", "", m.group(1)).lower().startswith("references")]
    return (md[:ms[-1].start()], md[ms[-1].start():]) if ms else (md, "")


def blocks(md: str) -> list[dict]:
    refs = _split_refs(md)[0]
    cut = len(refs) if len(refs) < len(md) else None
    out, section = [], ""
    for m in re.finditer(r"(?:[^\n]|\n(?![ \t]*\n))+", md):
        a, b = m.start(), m.end()
        text = m.group().strip()
        if not text:
            continue
        a += len(m.group()) - len(m.group().lstrip())
        b = a + len(text)
        if cut is not None and a >= cut:
            kind = "references"
        elif text.startswith("# ") and not out:
            kind = "title"
        elif text.startswith("#"):
            kind, section = "heading", re.sub(r"^#+\s*", "", text.splitlines()[0])
        elif text == NOTICE:
            kind = "notice"
        elif text.lstrip().startswith("|"):
            kind = "table"
        else:
            kind = "text"
        out.append({"id": f"B{len(out) + 1:02d}", "kind": kind, "start": a, "end": b, "section": section})
    return out


def _sentences(md: str, a: int, b: int) -> list[tuple[int, int]]:
    spans = []
    for line in re.finditer(r"[^\n]+(?:\n(?![ \t]*(?:[-*+]|\d+[.)])\s)[^\n]+)*", md[a:b]):
        s, e = a + line.start(), a + line.end()
        mk = _LIST.match(md, s)
        if mk and mk.end() <= e:
            s = mk.end()
        start = s
        for m in _END.finditer(md, s, e):
            word = re.search(r"([A-Za-z.]+)$", md[start:m.start()])
            if word and word.group(1).lower().rstrip(".") in ABBR:
                continue
            spans.append((start, m.end()))
            start = m.end()
            while start < e and md[start].isspace():
                start += 1
        if start < e and md[start:e].strip():
            spans.append((start, e - (len(md[start:e]) - len(md[start:e].rstrip()))))
    return spans


def passages(md: str) -> list[dict]:
    out = []
    for bl in blocks(md):
        if bl["kind"] == "text":
            spans, kind = _sentences(md, bl["start"], bl["end"]), "sentence"
        elif bl["kind"] == "table":
            rows = list(re.finditer(r"[^\n]+", md[bl["start"]:bl["end"]]))
            spans = [(bl["start"] + r.start(), bl["start"] + r.end()) for i, r in enumerate(rows)
                     if i > 0 and not re.fullmatch(r"[\s|:-]+", r.group())]
            kind = "row"
        else:
            continue
        for a, b in spans:
            out.append({"id": f"P{len(out) + 1:03d}", "kind": kind, "block": bl["id"], "start": a, "end": b,
                        "section": bl["section"], "text": md[a:b]})
    return out


def words(text: str) -> set[str]:
    """Content words of a text for the overlap measure: letters or numbers, no stop words, hyphens split."""
    return {w for w in re.findall(r"[a-z]+|\d+(?:\.\d+)?", text.lower()) if w not in STOP and (len(w) > 2 or w[0].isdigit())}


# ---------------------------------------------------------------- loading
def _json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


class Data:
    MIN_OVERLAP = 0.60          # a planned point is marked only when this share of its words stands in one sentence

    def __init__(self) -> None:
        self.problems: list[str] = []
        self.checks: dict[str, int] = {}
        self.idea = _json(RUN / "private/idea.json")["text"]
        self.study = _json(RUN / "private/study.json")
        self.manifest = _json(RUN / "private/manifest.json")
        led = _json(RUN / "private/ledger.json")
        self.documents = led["documents"]
        self.gold = {g["question_id"]: g for g in _json(RUN / "private/gold.json")}
        self.questions = {q["id"]: q["question"] for q in _json(RUN / "public/questions.json")}
        self.papers, self.meta = {}, {p["id"]: p for p in self.study["papers"]}
        for pid, doc in self.documents.items():
            raw = (RUN / doc["file"]).read_bytes()
            if hashlib.sha256(raw).hexdigest() != doc["sha256"]:
                self.problems.append(f"{pid}: the paper file does not have the hash the ledger records")
            self.papers[pid] = raw.decode("utf-8")
        self.checks["paper hashes equal the ledger"] = len(self.papers)
        self.passages = {pid: passages(md) for pid, md in self.papers.items()}
        # --- evidence: exact offsets from the ledger, verified
        self.evidence = {}
        ok = 0
        for e in led["evidence"]:
            text = self.papers[e["paper_id"]]
            if text[e["start"]:e["end"]] != e["quote"]:
                self.problems.append(f"{e['id']} ({e['paper_id']} {e['start']}-{e['end']}): text slice differs from the ledger quote")
                continue
            ok += 1
            own = next((p for p in self.passages[e["paper_id"]] if p["id"] == e["passage"]), None)
            if own is None or (own["start"], own["end"]) != (e["start"], e["end"]):
                self.problems.append(f"{e['id']}: passage {e['passage']} recomputed by the copied splitter has other borders")
            self.evidence[e["id"]] = e
        self.checks["ledger evidence spans: quote == text slice"] = ok
        self.n_evidence = len(led["evidence"])
        # --- which question uses which evidence, and in which role
        self.uses: dict[str, list[tuple[str, str, str]]] = {}        # E -> [(Q, role, item id)]
        for qid, g in self.gold.items():
            for role, key in (("required", "required_propositions"), ("qualification", "essential_qualifications"), ("context", "optional_context")):
                for i, it in enumerate(g.get(key, []), 1):
                    iid = it.get("id") or {"qualification": f"EQ{i}", "context": f"OC{i}"}[role]
                    for group in it["evidence_sets"]:
                        for e in group:
                            if e not in self.evidence:
                                self.problems.append(f"{qid} {iid}: evidence {e} is not in the ledger")
                            elif (qid, role, iid) not in self.uses.setdefault(e, []):
                                self.uses[e].append((qid, role, iid))
        self._plan()
        self._cells()
        self._systems()

    # --- planned points of the world, located in the published text by word overlap (the generator keeps no position)
    def _plan(self) -> None:
        """For each planned statement: the 1 to 3 neighbouring sentences of one paragraph that hold the largest share
        of its words (at least MIN_OVERLAP). A longer window must earn its length (0.10 per extra sentence).
        Abstract and conclusion are summaries, so a body section wins unless the summary is clearly closer (0.15).
        The generator itself uses the same kind of word overlap to find a cited statement
        (papers.published_passages)."""
        self.props = {k["id"]: k for k in self.study["propositions"]}
        self.located: dict[str, dict] = {}        # K -> {"start", "end", "score", "sentences", "section"}
        self.unlocated: list[str] = []
        for k in self.study["propositions"]:
            st = words(k["statement"])
            ps = [p for p in self.passages[k["paper"]] if p["kind"] == "sentence"]
            best = None
            for i in range(len(ps)):
                for size in (1, 2, 3):
                    w = ps[i:i + size]
                    if len(w) < size or any(x["block"] != w[0]["block"] for x in w):
                        continue
                    share = len(st & words(self.papers[k["paper"]][w[0]["start"]:w[-1]["end"]])) / len(st)
                    if share < self.MIN_OVERLAP:
                        continue
                    summary = any(s in w[0]["section"].lower() for s in ("abstract", "conclusion"))
                    key = (share - 0.10 * (size - 1) - (0.15 if summary else 0), -i)
                    if best is None or key > best[0]:
                        best = (key, share, w)
            if best is None:
                self.unlocated.append(k["id"])
                continue
            _, share, w = best
            self.located[k["id"]] = {"start": w[0]["start"], "end": w[-1]["end"], "score": share, "sentences": len(w),
                                     "section": w[0]["section"], "passages": [x["id"] for x in w]}
        self.checks["planned points located in the text by word overlap (of %d)" % len(self.props)] = len(self.located)

    # --- measurements of the world, located as table cells: row label = subject name, column header = context or level
    def _cells(self) -> None:
        ent = {e["id"]: e for e in self.study["entities"]}
        design_paper = {x["id"]: x["paper"] for x in self.study["designs"]}
        self.tables: dict[str, list[dict]] = {}
        for pid, md in self.papers.items():
            out = []
            for bl in blocks(md):
                if bl["kind"] != "table":
                    continue
                rows, pos = [], bl["start"]
                for line in md[bl["start"]:bl["end"]].split("\n"):
                    cells, at = [], pos
                    inner = line.strip()
                    off = pos + line.index("|") + 1
                    parts = inner.strip("|").split("|") if inner.startswith("|") else []
                    for part in parts:
                        s = off + (len(part) - len(part.lstrip()))
                        cells.append({"text": part.strip(), "start": s, "end": s + len(part.strip())})
                        off += len(part) + 1
                    rows.append({"start": pos, "end": pos + len(line), "cells": cells, "rule": bool(re.fullmatch(r"[\s|:-]+", line))})
                    pos += len(line) + 1
                    del at
                out.append({"block": bl, "rows": rows, "number": len(out) + 1})
            self.tables[pid] = out
        self.cells: dict[str, dict] = {}          # V -> {"paper","table","start","end","text"}
        self.unplaced_cells: list[str] = []
        for v in self.study["measurements"]:
            pid = design_paper[v["design"]]
            subject, context = ent[v["subject"]]["name"], ent[v["context"]]["name"] if v.get("context") else None
            hit = None
            for t in self.tables[pid]:
                head = [c["text"] for c in t["rows"][0]["cells"]]
                cols = [i for i, h in enumerate(head) if context and re.sub(r"\s*\(n = \d+\)$", "", h) == context]
                for r in t["rows"][2:]:
                    label = re.sub(r"\s*\(n = \d+\)$", "", r["cells"][0]["text"])
                    for ci in cols:
                        cell = r["cells"][ci]
                        if label == subject and _num(cell["text"]) == float(v["value"]) and hit is None:
                            hit = {"paper": pid, "table": t["number"], **cell}
            if hit and self.papers[pid][hit["start"]:hit["end"]] == hit["text"]:
                self.cells[v["id"]] = hit
            else:
                self.unplaced_cells.append(v["id"])
        self.checks["measurements located as table cells (of %d)" % len(self.study["measurements"])] = len(self.cells)

    # --- answers and scores of the two systems
    def _systems(self) -> None:
        self.answers, self.scores = {"N": {}, "pqa": {}}, {}
        for sysname in ("N", "pqa"):
            self.scores[sysname] = _json(EVAL / f"full/scores/{CID}.{sysname}.json")
            for qid in self.gold:
                self.answers[sysname][qid] = _json(EVAL / f"full/{sysname}/answers/{CID}_{qid}.json")
        self.compare = _json(EVAL / f"full/scores/{CID}.cmp.json")
        ops = [(_json(f).get("result") or {}).get("op") for f in sorted((EVAL / "full/N/answers").glob("H??_Q*.json"))]
        self.n_answers = {"all": len(ops), "points": ops.count("points"), "computed": len(ops) - ops.count("points")}
        # N cites character ranges of the library copy of the paper; the copy must equal the public paper
        ok = 0
        for qid, rec in self.answers["N"].items():
            for ev in rec.get("evidence") or []:
                pid = str(ev.get("paper", "")).replace(f"{CID}_", "")
                if pid not in self.papers:
                    continue
                lib = EVAL / f"full/lib/public/data/dataset/heldout/{CID}_{pid}/paper.md"
                if lib.exists() and lib.read_text(encoding="utf-8") != self.papers[pid]:
                    self.problems.append(f"library copy of {pid} differs from the public paper")
                quote = next((u.get("quote") for u in rec["result"].get("used", []) if u.get("start") == ev["start"] and u.get("quote")), None)
                if quote is not None and self.papers[pid][ev["start"]:ev["end"]] != quote:
                    self.problems.append(f"N {qid}: cited range {pid} {ev['start']}-{ev['end']} differs from its quote")
                else:
                    ok += 1
        self.checks["character ranges cited by N: inside the paper, quote == text slice where a quote is recorded"] = ok


def _num(s: str):
    try:
        return float(s)
    except ValueError:
        return None


D = Data()

if __name__ == "__main__":
    for k, v in D.checks.items():
        print(f"{v:4d}  {k}")
    print("problems:", D.problems or "none")
    print("not located (planned points):", D.unlocated)
    print("not located (measurements):", D.unplaced_cells)
    for k, loc in D.located.items():
        p = D.props[k]
        print(k, p["paper"][-1], p["type"][:12], f"{loc['score']:.2f}", loc["sentences"], loc["section"][:16], "|", p["statement"][:60], "||",
              D.papers[p["paper"]][loc["start"]:loc["end"]][:60])
