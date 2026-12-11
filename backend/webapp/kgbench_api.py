"""/api/kgbench: what the Collections and Evaluation pages read. Read-only: files only, no model call, no writes.

    GET /api/kgbench/collections                   [{id, status, stage, idea, papers, questions, has_gold, ...}]
    GET /api/kgbench/collections/{run}             {..., papers: [{id, file, title, text}], questions: [{id, question}]}
    GET /api/kgbench/collections/{run}/gold        {private: true, questions: [...gold...], evidence: {E001: {...}}}
    GET /api/kgbench/collections/{run}/evaluation  {private: true, runs: [{id, arms: [...], questions: [...]}]}
    GET /api/kgbench/evaluation                    [{id, status, questions, runs: [{id, arms: [...]}]}]  (no answers)

A collection is one folder runs/kgbench/<run>/ written by `paperfactory.kgbench` (its README and CONTRACT.md):
`public/` holds the papers and questions an answering system may see, `private/` the idea, manifest, gold and ledger.
A run that is still being made has no manifest yet (status "in_progress", `stage` = the last finished step), and a
run can lack any file: every reader here returns what exists and leaves the rest empty.

**Gold is private evaluation material.** The gold and evaluation endpoints exist for a person inspecting the
benchmark in this tool. No answering system calls them (the research agent and PaperQA2 read `public/` only).

Answers of N in the new format also carry `claims` ([{id, text, type, cites: [{evidence_id, paper, start, end,
start_line, end_line, quote}]}], the quote cut to 600 characters) and `unresolved` (open questions, list of str);
other systems have neither key.

Evidence offsets: `start`/`end` in the ledger are Python string offsets (code points) into the paper file; the
frontend turns them into JavaScript offsets (frontend/src/lib/offsets.ts). `ok` says the quote still sits there.

Evaluation files are found by what they are, not by a fixed name (the layout of an evaluation is not part of
the generator's contract):
- places: `<run>/downstream/`, `<run>/eval/` (all of it belongs to the run) and each folder of EVAL_ROOTS
  (runs/kgbench/heldout_eval/<name>/ and runs/kgbench/eval/<name>/, the runs of the Run systems page; shared by
  several collections). In a shared folder a file belongs to a collection when its name starts with the collection
  key (`H03_Q01.json`), when a part of its path is the key (`H03`, `heldout_H03`), or when the folder's
  `lib/private/status.json` names only that collection. The key of a collection is `H03` for `heldout_H03`; a
  folder with `lib/private/collections.json` ({key: collection}) says its own keys (`C01`) and holds no others.
- a score report is a JSON object with `questions` and `summary` (thesis-scorer `score-kgbench`: paper pass, find,
  claim and caveat coverage, rubric complete) or with `questions` and `totals` (the older number scorer).
- an answer is a JSON object with `qid` and `answer` or `sentence` in a file named like a question id.
- the system is the record's `system`, else a part of the path: `N`/`evqa...` is N, `pqa`/`paperqa...` is PaperQA2.
One "run" of the result is one evaluation: the shared folder's name (`practice`, `full`), or the question set of a
downstream folder (`setB`). Other words of the path (`minilm`) keep two versions of one system apart. When one
system has several answers to a question (a raw record and the scorer's copy, a second try in `pqa2/`), the
newest file is shown. The layout heldout_eval/scripts/score_all.sh writes is one case of these rules:
`<name>/N/answers/H03_Q01.json`, `<name>/scorer_in/H03.pqa/Q01.json`, `<name>/scores/H03.N.json`.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from evqa.paths import REPO

RUNS = REPO / "runs" / "kgbench"                  # module variables so tests can monkeypatch them
EVAL_ROOTS = (RUNS / "heldout_eval", RUNS / "eval")   # evaluations of several collections; eval/: started on the Run systems page
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{0,60}$")
STAGES = ("world", "briefs", "papers", "integrity", "qf_candidates", "qf_gold", "validated")   # generate.py, in order
STATUSES = ("ok", "development_only", "insufficient_questions", "integrity_failed", "failed")
QID_FILE = re.compile(r"^(?:(?P<owner>[A-Za-z0-9]+)_)?(?P<qid>[A-Za-z]{1,3}\d{1,4})\.json$")
SKIP_DIRS = {"index", "stage", "lib", "scripts", "data", "public", "private", "pqa_papers", "__pycache__"}
NOISE = {"json", "score", "scores", "report", "answers", "answer", "agent", "scorer", "scored", "in", "downstream", "eval"}
MAX_DEPTH, MAX_BYTES, WALK_SECONDS = 5, 30_000_000, 5.0
GOLD_NOTE = ("Private evaluation material: the gold answers, the evidence and the scores are shown only in this "
             "inspection tool. No answering system ever reads them.")

router = APIRouter(prefix="/kgbench")
_cache: dict[Path, tuple[int, Any]] = {}          # file -> (mtime, parsed)
_walks: dict[Path, tuple[float, list[Path]]] = {}  # evaluation folder -> (when, its JSON files)


def _read(file: Path) -> Any:
    """A JSON file, parsed once per change of the file; None when it is missing, too big or not whole yet."""
    try:
        stat = file.stat()
    except OSError:
        return None
    hit = _cache.get(file)
    if hit and hit[0] == stat.st_mtime_ns:
        return hit[1]
    data = None
    if stat.st_size <= MAX_BYTES:
        try:
            data = json.loads(file.read_bytes().decode("utf-8"))
        except (OSError, ValueError):
            data = None                           # another process is writing it: next request reads it again
    _cache[file] = (stat.st_mtime_ns, data)
    return data


def _run_dir(run: str) -> Path:
    root = RUNS / run
    if not NAME.match(run) or not ((root / "public").is_dir() or (root / "private").is_dir()):
        raise HTTPException(404, f"no collection {run!r}")
    return root


def _title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def _paper_files(root: Path) -> dict[str, Path]:
    """Paper id -> file. Ids come from the ledger (PaperA -> public/papers/paper_a.md), else from the file name."""
    folder = root / "public" / "papers"
    try:
        files = sorted(f for f in folder.iterdir() if f.suffix == ".md" and f.is_file())
    except OSError:
        return {}
    ledger = _read(root / "private" / "ledger.json")
    named = {}
    if isinstance(ledger, dict) and isinstance(ledger.get("documents"), dict):
        named = {Path(str(d.get("file", ""))).name: pid for pid, d in ledger["documents"].items() if isinstance(d, dict)}
    out = {}
    for f in files:
        if f.resolve().is_relative_to(folder.resolve()):
            out[named.get(f.name) or "Paper" + f.stem.split("_")[-1].upper()] = f
    return dict(sorted(out.items()))


def _questions(root: Path) -> list[dict[str, str]] | None:
    data = _read(root / "public" / "questions.json")
    if not isinstance(data, list):
        return None
    return [{"id": str(q["id"]), "question": str(q.get("question", ""))} for q in data if isinstance(q, dict) and "id" in q]


def _stage(root: Path) -> str | None:
    """The last finished step of a run that is still being made (the stage cache of generate.py)."""
    try:
        done = {f.stem for f in (root / "private" / "stages").iterdir()}
    except OSError:
        return None
    last = [s for s in STAGES if s in done]
    return last[-1] if last else None


def _summary(run: str, root: Path) -> dict[str, Any]:
    manifest = _read(root / "private" / "manifest.json")
    manifest = manifest if isinstance(manifest, dict) else {}
    idea = _read(root / "private" / "idea.json")
    questions = _questions(root)
    counts = manifest.get("counts") if isinstance(manifest.get("counts"), dict) else {}
    status = manifest.get("status")
    return {"id": run,
            "status": status if status in STATUSES else "in_progress" if (root / "private" / "stages").is_dir() else "unknown",
            "stage": None if manifest else _stage(root),
            "failed_stage": manifest.get("failed_stage"), "error": str(manifest["error"])[:400] if manifest.get("error") else None,
            "idea": str(idea.get("text", "")) if isinstance(idea, dict) else "",
            "model": manifest.get("model"), "seconds": manifest.get("seconds"),
            "papers": len(_paper_files(root)), "questions": len(questions) if questions is not None else None,
            "has_gold": (root / "private" / "gold.json").is_file() and (root / "private" / "ledger.json").is_file(),
            "review_queue": counts.get("review_queue"),
            "rejected": sum(v for v in (counts.get("questions_rejected_by_reason") or {}).values() if isinstance(v, int))
            if counts else None}


def _collections() -> list[tuple[str, Path]]:
    try:
        names = sorted(d.name for d in RUNS.iterdir() if d.is_dir() and NAME.match(d.name))
    except OSError:
        return []
    return [(n, RUNS / n) for n in names if (RUNS / n / "public").is_dir() or (RUNS / n / "private").is_dir()]


@router.get("/collections", tags=["kgbench"])
def collections() -> list[dict[str, Any]]:
    return [_summary(run, root) for run, root in _collections()]


@router.get("/collections/{run}", tags=["kgbench"])
def collection(run: str) -> dict[str, Any]:
    root = _run_dir(run)
    papers = []
    for pid, file in _paper_files(root).items():
        text = file.read_bytes().decode("utf-8")          # no newline translation: the ledger offsets count this text
        papers.append({"id": pid, "file": file.name, "title": _title(text, pid), "text": text})
    return {**_summary(run, root), "papers": papers, "questions": _questions(root) or []}


def _sets(value: Any) -> list[list[str]]:
    return [[str(e) for e in group] for group in value if isinstance(group, list)] if isinstance(value, list) else []


@router.get("/collections/{run}/gold", tags=["kgbench"])
def gold(run: str) -> dict[str, Any]:
    """PRIVATE: the gold of every question and the evidence passages it points at. For inspection only."""
    root = _run_dir(run)
    data, ledger = _read(root / "private" / "gold.json"), _read(root / "private" / "ledger.json")
    if not isinstance(data, list):
        raise HTTPException(404, f"collection {run!r} has no gold yet")
    texts = {pid: f.read_bytes().decode("utf-8") for pid, f in _paper_files(root).items()}
    evidence = {}
    for e in (ledger.get("evidence") if isinstance(ledger, dict) else None) or []:
        if not isinstance(e, dict) or not isinstance(e.get("start"), int) or not isinstance(e.get("end"), int):
            continue
        paper, quote = str(e.get("paper_id", "")), str(e.get("quote", ""))
        evidence[str(e.get("id"))] = {"id": str(e.get("id")), "paper": paper, "section": e.get("section") or "", "quote": quote,
                                      "start": e["start"], "end": e["end"],
                                      "ok": texts.get(paper, "")[e["start"]:e["end"]] == quote and quote != ""}
    validation = _read(root / "private" / "validation.json")
    statuses = validation.get("statuses") if isinstance(validation, dict) and isinstance(validation.get("statuses"), dict) else {}
    out = []
    for g in data:
        if not isinstance(g, dict) or "question_id" not in g:
            continue
        seen = statuses.get(g["question_id"]) if isinstance(statuses.get(g["question_id"]), dict) else {}
        out.append({
            "id": str(g["question_id"]), "category": g.get("category") or "", "reference_answer": g.get("reference_answer") or "",
            "verdict": g.get("verdict"), "min_papers": g.get("min_papers"),
            "required_propositions": [{"id": str(p.get("id", "")), "text": str(p.get("meaning", "")), "evidence_sets": _sets(p.get("evidence_sets"))}
                                      for p in g.get("required_propositions") or [] if isinstance(p, dict)],
            "essential_qualifications": [{"text": str(p.get("text", "")), "evidence_sets": _sets(p.get("evidence_sets"))}
                                         for p in g.get("essential_qualifications") or [] if isinstance(p, dict)],
            "optional_context": [{"text": str(p.get("text", "")), "evidence_sets": _sets(p.get("evidence_sets"))}
                                 for p in g.get("optional_context") or [] if isinstance(p, dict)],
            "unjustified_conclusions": [str(t) for t in g.get("unjustified_conclusions") or []],
            "flags": [str(f) for f in seen.get("flags") or []]})
    return {"collection": run, "private": True, "note": GOLD_NOTE, "questions": out, "evidence": evidence}


# --- evaluation: answers and scores of the answering systems -----------------------------------------------------

def _keys(run: str) -> set[str]:
    """The names a shared evaluation uses for a collection: heldout_H03 is also H03."""
    short = re.fullmatch(r"heldout_(H\d+)", run)
    return {run, short.group(1)} if short else {run}


def _tokens(rel: Path) -> list[str]:
    return [t for part in rel.parts for t in re.split(r"[^A-Za-z0-9]+", part) if t]


def _family(tokens: list[str], system: str = "") -> str | None:
    for t in ([system] if system else []) + tokens:
        low = t.lower()
        if low.startswith("paperqa") or re.fullmatch(r"pqa\d*", low):     # pqa2, pqa3: a later try of the same system
            return "PaperQA2"
        if t == "N" or low.startswith("evqa"):
            return "N"
    return system or None


def _walk(folder: Path, depth: int = 0) -> list[Path]:
    """The JSON files below a folder, without the big or private parts (indexes, libraries, gold)."""
    out: list[Path] = []
    try:
        entries = sorted(os.scandir(folder), key=lambda e: e.name)
    except OSError:
        return out
    for e in entries:
        if e.is_dir(follow_symlinks=False):
            if depth < MAX_DEPTH and e.name not in SKIP_DIRS and not re.match(r"slots|lib\d*$|\.", e.name):
                out.extend(_walk(Path(e.path), depth + 1))
        elif e.name.endswith(".json") and not e.name.startswith("."):
            out.append(Path(e.path))
    return out


def _files(place: Path) -> list[Path]:
    """`_walk`, kept for a few seconds: the list of all collections looks into the shared folders once, not per run."""
    hit = _walks.get(place)
    if hit is None or time.monotonic() - hit[0] > WALK_SECONDS:
        hit = _walks[place] = (time.monotonic(), _walk(place))
    return hit[1]


def _places(run: str, root: Path) -> list[tuple[Path, str | None]]:
    """(folder, evaluation name) to look in: the run's own folders (name from the path) and the shared ones."""
    out: list[tuple[Path, str | None]] = [(root / n, None) for n in ("downstream", "eval") if (root / n).is_dir()]
    for shared in EVAL_ROOTS:
        try:
            out.extend((d, d.name) for d in sorted(shared.iterdir()) if d.is_dir() and d.name not in SKIP_DIRS)
        except OSError:
            continue
    return out


def _sources(run: str, root: Path) -> dict[str, dict[str, dict[str, Any]]]:
    """evaluation -> arm -> {family, variant, report: (file, data) | None, answers: {qid: file}}."""
    found: dict[str, dict[str, dict[str, Any]]] = {}
    folders: dict[Path, str | None] = {}                        # answer folder -> its records' `system`, None: no answers
    for place, name in _places(run, root):
        only, keys = None, _keys(run)
        if name is not None:                                    # a shared folder: which collections does it hold?
            named_keys = _read(place / "lib" / "private" / "collections.json")
            if isinstance(named_keys, dict):                    # it says so itself: {key: collection}
                mine = {str(k) for k, v in named_keys.items() if v == run}
                if not mine:
                    continue
                keys = keys | mine
            status = _read(place / "lib" / "private" / "status.json")
            only = isinstance(status, dict) and len(status) == 1 and next(iter(status)) in keys
        for file in _files(place):
            rel = file.relative_to(place)
            tokens = _tokens(rel)
            named = QID_FILE.match(file.name)
            if name is not None:
                owner = named.group("owner") if named else None
                if owner is not None and re.fullmatch(r"[HC]\d+", owner) and owner not in keys:
                    continue                                    # another collection's answer
                if not (owner in keys or keys & set(tokens) or only):
                    continue
            record = None if named else _read(file)
            report = isinstance(record, dict) and isinstance(record.get("questions"), dict) and (
                isinstance(record.get("summary"), dict) or isinstance(record.get("totals"), dict))
            if not named and not report:
                continue
            if named:                                           # one record tells what the whole folder holds
                if file.parent not in folders:
                    first = _read(file)
                    folders[file.parent] = str(first.get("system") or "") if isinstance(first, dict) and "qid" in first and (
                        "answer" in first or "sentence" in first) else None
                system = folders[file.parent]
                if system is None:
                    continue
            else:
                system = str(record.get("system") or "")
            family = _family(tokens[:-2] if named else tokens, system) or (rel.parts[0] if len(rel.parts) > 1 else "system")
            sets = [t for t in tokens if re.fullmatch(r"set[A-Za-z0-9]+", t)]
            evaluation = name or (sets[0] if sets else place.name)
            drop = NOISE | keys | {evaluation, family, system, "N", "pqa"} | set(system.split("-"))
            variant = sorted({t for t in (tokens[:-2] if named else tokens) if t not in drop
                              and not re.fullmatch(r"shard\d+|evqa\w*|paperqa\w*|pqa\d*|[A-Za-z]{1,3}\d{1,4}", t)})
            arm = found.setdefault(evaluation, {}).setdefault(" ".join([family, *variant]), {
                "family": family, "variant": " ".join(variant), "report": None, "answers": {}})
            if named:
                old = arm["answers"].get(named.group("qid"))
                if old is None or old.stat().st_mtime_ns <= file.stat().st_mtime_ns:
                    arm["answers"][named.group("qid")] = file
            elif arm["report"] is None or arm["report"][0].stat().st_mtime_ns <= file.stat().st_mtime_ns:
                arm["report"] = (file, record)
    return found


def _rel(file: Path) -> str:
    return str(file.relative_to(RUNS)) if file.is_relative_to(RUNS) else file.name


def _arm_summary(arm: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"answers": len(arm["answers"]), "scored": arm["report"] is not None, "format": None, "report": None}
    if arm["report"] is None:
        return out
    file, data = arm["report"]
    out["report"] = _rel(file)
    if isinstance(data.get("summary"), dict):
        out["format"] = "kgbench"
        out.update({k: data["summary"].get(k) for k in (
            "questions", "answer_scorable", "paper_scorable", "retrieval_scorable", "paper_pass", "complete_evidence",
            "median_find_recall", "mean_claim_coverage", "mean_caveat_coverage", "answers_with_contradiction",
            "answers_with_listed_overclaim", "rubric_complete")})
        out["answers"] = max(out["answers"], sum(1 for q in data["questions"].values() if isinstance(q, dict) and q.get("scorable")))
    else:
        out["format"] = "numbers"
        total = (data.get("totals") or {}).get("all") or {}
        out.update({"questions": total.get("n"), "right": total.get("right")})
        out["answers"] = max(out["answers"], len(data["questions"]))
    return out


def _judged(items: Any) -> list[dict[str, Any]]:
    return [{"text": str(i.get("text", "")), "entailment": bool(i.get("entailment")), "contradiction": bool(i.get("contradiction"))}
            for i in items or [] if isinstance(i, dict)]


def _score(q: Any) -> dict[str, Any] | None:
    """One question of a score report, in the few fields the page shows."""
    if not isinstance(q, dict):
        return None
    if "right" in q:                                            # the older number scorer
        cited = q.get("cited") if isinstance(q.get("cited"), dict) else {}
        return {"format": "numbers", "scorable": True, "right": bool(q["right"]), "checks": q.get("checks") or {},
                "cited_f1": cited.get("f1"), "type": q.get("type")}
    answer = q.get("answer") if isinstance(q.get("answer"), dict) else {}
    found = q.get("retrieval") if isinstance(q.get("retrieval"), dict) else {}
    return {"format": "kgbench", "scorable": bool(q.get("scorable")),
            "paper_pass": found.get("paper_pass"), "find_recall": found.get("find_recall"),
            "complete_evidence": found.get("complete_evidence"), "unneeded_papers": found.get("unneeded_papers") or [],
            "find_note": q.get("retrieval_unavailable"),
            "claim_coverage": answer.get("claim_coverage"), "caveat_coverage": answer.get("caveat_coverage"),
            "contradiction": answer.get("contradiction"), "overclaim": answer.get("overclaim"),
            "rubric_complete": answer.get("rubric_complete"),
            "claims": _judged(answer.get("claims")), "caveats": _judged(answer.get("caveats")),
            "overclaims": _judged(answer.get("overclaims"))}


def _claims(a: dict[str, Any], ev: Any) -> list[dict[str, Any]]:
    """The claims of a new-format N answer, each with the evidence passages it cites (looked up by evidence_id)."""
    by_id = {e["evidence_id"]: e for e in ev or [] if isinstance(e, dict) and e.get("evidence_id")}
    out = []
    for c in a.get("claims") or []:
        if not isinstance(c, dict):
            continue
        cites = []
        for eid in c.get("evidence_ids") or []:
            e = by_id.get(eid)
            if e is None:
                continue
            cites.append({"evidence_id": eid, "paper": e.get("document_id"), "start": e.get("start_char"), "end": e.get("end_char"),
                          "start_line": e.get("start_line"), "end_line": e.get("end_line"), "quote": str(e.get("text") or "")[:600]})
        out.append({"id": str(c.get("claim_id") or ""), "text": str(c.get("text") or ""), "type": c.get("type"), "cites": cites})
    return out


def raw_view(r: dict[str, Any]) -> dict[str, Any]:
    """One raw answer of N (new: `answer` is an object, `evidence` a list, `resource`; old: `sentence`, `cost`) or of
    another system (`answer` is the text), reduced to text, status, error, termination, cited evidence, resources."""
    a = r.get("answer")
    if isinstance(a, dict):                                       # new N format
        text, status = a.get("answer"), a.get("status")
        ev = r.get("evidence")
        res = r.get("resource") if isinstance(r.get("resource"), dict) else {}
        tokens = res.get("tokens_estimated")
        if tokens is None and (res.get("input_tokens") is not None or res.get("output_tokens") is not None):
            tokens = (res.get("input_tokens") or 0) + (res.get("output_tokens") or 0)
        seconds = res.get("seconds")
        error = r.get("error")
        claims = _claims(a, ev) if isinstance(a.get("claims"), list) and a["claims"] else None
        unresolved = [str(u) for u in a.get("unresolved") or []] if isinstance(a.get("unresolved"), list) else []
    else:
        text = a if a is not None else r.get("sentence")
        claims, unresolved = None, []
        status, ev, res, seconds, error = r.get("status"), r.get("evidence"), {}, r.get("seconds"), r.get("error")
        cost = (r.get("cost") or {}).get("total") if isinstance(r.get("cost"), dict) else None
        tokens = (cost.get("prompt_tokens") or 0) + (cost.get("completion_tokens") or 0) if isinstance(cost, dict) else None
    if status == "error" and not error and isinstance(text, str):
        error = text
    return {"text": text if isinstance(text, str) else None, "status": status, "error": error if isinstance(error, str) else None,
            "termination": r.get("termination") if isinstance(r.get("termination"), str) else None,
            "evidence": len(ev) if isinstance(ev, list) else None, "tokens": tokens,
            "llm_calls": res.get("llm_calls"), "tool_calls": res.get("tool_calls"),
            "seconds": seconds if isinstance(seconds, (int, float)) else None,
            "claims": claims, "unresolved": unresolved or None}


def _answer(file: Path | None, scored: Any) -> dict[str, Any]:
    record = _read(file) if file else None
    record = record if isinstance(record, dict) else {}
    view = raw_view(record)
    text = view["text"]
    if not isinstance(text, str) and isinstance(scored, dict) and isinstance(scored.get("answer"), dict):
        text = scored["answer"].get("text")
    seconds = view["seconds"]
    if seconds is None and isinstance(scored, dict) and isinstance(scored.get("seconds"), (int, float)):
        seconds = scored["seconds"]
    error = view["error"]
    return {"answer": text if isinstance(text, str) else None, "status": view["status"] or ("error" if error else None),
            "error": error[:300] if error else None, "seconds": seconds,
            **{k: view[k] for k in ("termination", "evidence", "tokens", "llm_calls", "tool_calls", "claims", "unresolved") if view[k] is not None}}


def _evaluation(run: str, root: Path, detail: bool) -> list[dict[str, Any]]:
    own = _questions(root) or []
    own_ids = [q["id"] for q in own]
    out = []
    for name, arms in sorted(_sources(run, root).items()):
        ordered = sorted(arms.items(), key=lambda kv: ({"N": 0, "PaperQA2": 1}.get(kv[1]["family"], 2), kv[0]))
        entry: dict[str, Any] = {"id": name, "arms": [{"id": arm_id, "family": arm["family"], "variant": arm["variant"],
                                                       **_arm_summary(arm)} for arm_id, arm in ordered]}
        seen = {qid for _, arm in ordered for qid in [*arm["answers"], *(arm["report"][1]["questions"] if arm["report"] else [])]}
        entry["own_questions"] = bool(seen) and seen <= set(own_ids)
        if detail:
            text = {q["id"]: q["question"] for q in own} if entry["own_questions"] else _set_questions(root, name)
            rows = []
            for qid in (own_ids if entry["own_questions"] else sorted(seen)):
                row: dict[str, Any] = {"id": qid, "question": text.get(qid, ""), "arms": {}}
                for arm_id, arm in ordered:
                    scored = arm["report"][1]["questions"].get(qid) if arm["report"] else None
                    file = arm["answers"].get(qid)
                    if file is None and (scored is None or not (isinstance(scored, dict) and scored.get("scorable"))):
                        continue                                # not run for this system (a report lists every question)
                    row["arms"][arm_id] = {**_answer(file, scored), "score": _score(scored)}
                    if not row["question"] and file is not None:
                        record = _read(file)
                        row["question"] = str((record or {}).get("question") or (record or {}).get("question_sent") or "")
                rows.append(row)
            entry["questions"] = rows
        out.append(entry)
    return out


def _set_questions(root: Path, name: str) -> dict[str, str]:
    """The question texts of a downstream question set (<run>/downstream/public/<set>.questions.jsonl)."""
    out = {}
    for folder in ("downstream", "eval"):
        try:
            lines = (root / folder / "public" / f"{name}.questions.jsonl").read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                q = json.loads(line)
            except ValueError:
                continue
            if isinstance(q, dict) and "qid" in q:
                out[str(q["qid"])] = str(q.get("question", ""))
    return out


@router.get("/collections/{run}/evaluation", tags=["kgbench"])
def evaluation(run: str) -> dict[str, Any]:
    """PRIVATE: per question, the answer of each system and what the scorer found. Empty `runs`: not run yet."""
    root = _run_dir(run)
    return {"collection": run, "private": True, "note": GOLD_NOTE, "questions": len(_questions(root) or []),
            "runs": _evaluation(run, root, detail=True)}


@router.get("/evaluation", tags=["kgbench"])
def evaluations() -> list[dict[str, Any]]:
    """Per collection: which systems ran and their totals (no answers)."""
    out = []
    for run, root in _collections():
        s = _summary(run, root)
        out.append({"id": run, "status": s["status"], "idea": s["idea"], "questions": s["questions"],
                    "runs": _evaluation(run, root, detail=False)})
    return out
