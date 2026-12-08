"""/api/evqa/runs: the Workbench runs pane. Read-only over runs/evqa/<run_id>/ (contracts in evqa/contracts.py).

    GET /api/evqa/runs             every run folder (a folder with a config.yaml): run_id, config name, domain, split,
                                   system (evqa or a baseline such as paperqa2-rag, evqa/baselines), label (the
                                   short system name of the plots page: ours, closed-book, pqa-rag, ...), kind
                                   (bench | ask | run), mtime, has eval.json, score (answer score of eval.json)
    GET /api/evqa/runs/{run_id}    config, per question spec/find/rows/answer (evqa) or find/answer_text (baseline),
                                   claims (`evqa eval --text`), the question's own events, the run's events tail,
                                   eval.json if present. When eval.json has no per-question part (benchmark runs
                                   are scored with `evqa eval --text` only), "questions" is filled from
                                   eval_text.json: the answer score per question and, per true value, found or not.

A run_id must name an existing direct child folder of RUNS_ROOT (no paths, no dots); files are read as JSON, never
validated, so a half-written run still shows. Mount with `app.include_router(router, prefix="/api")`.
"""
from __future__ import annotations

import json
import re
from collections import deque
from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter, HTTPException

from evqa import scoring
from evqa.paths import DATASET, REPO

RUNS_ROOT = REPO / "runs" / "evqa"      # module variable so tests can monkeypatch it
EVENTS_TAIL = 200
QFILES = ("spec.json", "answer.json", "answer_text.json", "claims.json")   # absent file -> null
Q_EVENTS = 300                  # at most this many events per question (the newest)
NOT_QUESTIONS = ("baseline", "ask")   # run sub-folders that are not questions (a baseline's or the Ask pane's files)
QLINES = ("find.jsonl", "rows.jsonl")
QID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]*$")
RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]*$")

router = APIRouter(prefix="/evqa")


def _config(run: Path) -> dict[str, Any]:
    p = run / "config.yaml"
    if not p.is_file():
        return {}
    try:
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        return {"_error": "config.yaml is not valid YAML"}
    return data if isinstance(data, dict) else {}


def _json(p: Path) -> Any:
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"_error": f"{p.name} is not valid JSON"}


def _lines(p: Path, tail: int | None = None) -> list[Any]:
    if not p.is_file():
        return []
    with p.open(encoding="utf-8") as fh:
        raw = deque(fh, maxlen=tail) if tail else list(fh)
    out = []
    for line in raw:
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                out.append({"_error": "line is not valid JSON"})
    return out


def _run(run_id: str) -> Path:
    root = Path(RUNS_ROOT)
    if not RUN_ID.match(run_id) or ".." in run_id:
        raise HTTPException(404, f"no run {run_id!r}")
    path = root / run_id
    if not (path.is_dir() and not path.is_symlink() and path.resolve().parent == root.resolve()):
        raise HTTPException(404, f"no run {run_id!r}")
    return path


@router.get("/runs")
def runs() -> list[dict[str, Any]]:
    root = Path(RUNS_ROOT)
    if not root.is_dir():
        return []
    out = []
    for d in root.iterdir():
        if not d.is_dir() or d.is_symlink() or not RUN_ID.match(d.name):
            continue
        if not (d / "config.yaml").is_file():    # logs, archives, compare tables: not a run
            continue
        cfg = _config(d)
        ev = _json(d / "eval.json")
        totals = ev.get("totals") if isinstance(ev, dict) and isinstance(ev.get("totals"), dict) else {}
        score = totals.get("l3_text", totals.get("l3"))
        out.append({"run_id": d.name, "name": cfg.get("name"), "domain": cfg.get("domain"),
                    "split": cfg.get("split"), "system": cfg.get("system") or "evqa", "label": _label(cfg),
                    "kind": "ask" if d.name.startswith("ask-") else "bench" if cfg.get("mode") == "benchmark" else "run",
                    "closed_book": bool(cfg.get("closed_book", False)), "mtime": d.stat().st_mtime,
                    "has_eval": (d / "eval.json").is_file(),
                    "score": score if isinstance(score, (int, float)) and not isinstance(score, bool) else None})
    return sorted(out, key=lambda r: r["mtime"], reverse=True)


def _label(cfg: dict[str, Any]) -> str:
    """The short system name of a run: ours, closed-book, pqa-rag, pqa-agent, pqa-agent-fixed, ..."""
    system = cfg.get("system") or "evqa"
    if system == "evqa":
        return "closed-book" if cfg.get("closed_book") else "ours"
    if system == "paperqa2-rag":
        return "pqa-rag"
    if system == "paperqa2-agent":
        base = cfg.get("baseline") if isinstance(cfg.get("baseline"), dict) else {}
        settings = base.get("settings") if isinstance(base.get("settings"), dict) else {}
        return "pqa-agent-fixed" if settings.get("agent_type") == "fake" else "pqa-agent"
    return str(system)


def _events_by_question(d: Path) -> dict[str, list[Any]]:
    """Each question's own events (the newest Q_EVENTS), read from the whole events.jsonl."""
    out: dict[str, deque[Any]] = {}
    for e in _lines(d / "events.jsonl"):
        qid = e.get("qid") if isinstance(e, dict) else None
        if isinstance(qid, str):
            out.setdefault(qid, deque(maxlen=Q_EVENTS)).append(e)
    return {k: list(v) for k, v in out.items()}


def _num(x: Any) -> float | None:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _true_values(g: dict[str, Any] | None) -> dict[str, str]:
    """row id -> the true value in plain words, from one gold file (table rows and listed entities)."""
    answer = g.get("answer") if isinstance(g, dict) and isinstance(g.get("answer"), dict) else {}
    out: dict[str, str] = {}
    for r in answer.get("table") or []:
        if isinstance(r, dict) and isinstance(r.get("row"), str):
            cells = ", ".join(str(v) for v in (r.get("cells") or {}).values())
            value = f"{r.get('value', '')} {r.get('unit', '')}".strip()
            out[r["row"]] = f"{cells}: {value}" if cells else value
    for e in answer.get("entities") or []:
        if isinstance(e, dict) and isinstance(e.get("row"), str):
            out[e["row"]] = str(e.get("label") or e.get("id") or "")
    return out


def _records(domain: str) -> list[dict[str, Any]]:
    """The question records of a domain (data/dataset/<domain>/questions/*.jsonl); unreadable lines are skipped."""
    out = []
    for path in sorted((DATASET / domain / "questions").glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line) if line.strip() else None
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict) and isinstance(rec.get("qid"), str):
                out.append(rec)
    return out


def _fill_text_scores(d: Path, cfg: dict[str, Any], ev: Any) -> Any:
    """eval.json of a benchmark run holds totals only; its per-question scores are in eval_text.json. Give the panes
    one shape: eval["questions"][qid] = {qid, type, answerable, facts: [], l3_text: {...}, targets: [...]}.
    An eval.json that already has per-question scores is returned as it is."""
    text = _json(d / "eval_text.json")
    if not isinstance(text, dict) or "_error" in text or not isinstance(text.get("questions"), dict):
        return ev
    if ev is None:
        ev = {"run_id": d.name, "domain": cfg.get("domain"), "system": cfg.get("system") or "evqa",
              "totals": text.get("totals") if isinstance(text.get("totals"), dict) else {}}
    if not isinstance(ev, dict) or "_error" in ev or ev.get("questions"):
        return ev
    domain = cfg.get("domain") if isinstance(cfg.get("domain"), str) and cfg["domain"].isidentifier() else ""
    recs = {r["qid"]: r for r in _records(domain)} if domain else {}
    questions: dict[str, Any] = {}
    for qid, t in text["questions"].items():
        if not isinstance(t, dict):
            continue
        rec = recs.get(qid, {})
        matched = t.get("matched") if isinstance(t.get("matched"), dict) else {}
        truth = _true_values(scoring.gold(domain).get(qid)) if matched and domain else {}
        questions[qid] = {
            "qid": qid, "type": rec.get("type", ""), "answerable": rec.get("answerable", True), "facts": [],
            "question": rec.get("question"),
            "l3_text": {"score": _num(t.get("score")), "exact": bool(t.get("exact")), "claims": t.get("claims"),
                        "recall": _num(t.get("recall")), "precision": _num(t.get("precision")),
                        "dropped": t.get("dropped"), "cannot_answer": t.get("cannot_answer"),
                        "said_not_reported": t.get("said_not_reported"), "hallucination": t.get("hallucination")},
            "targets": [{"id": k, "truth": truth.get(k, ""), "found": bool(v)} for k, v in matched.items()]}
    totals = dict(ev.get("totals") or {})
    ttypes = (text.get("totals") or {}).get("per_type") if isinstance(text.get("totals"), dict) else None
    if isinstance(ttypes, dict):      # eval_text.json also knows how many questions and exact answers per type
        mine = totals.get("per_type") if isinstance(totals.get("per_type"), dict) else {}
        totals["per_type"] = {k: {**(v if isinstance(v, dict) else {}), **(mine.get(k) or {})}
                              for k, v in ttypes.items()}
    totals.setdefault("questions", len(questions))
    return {**ev, "totals": totals, "questions": questions, "text_only": True}


@router.get("/runs/{run_id}")
def run(run_id: str) -> dict[str, Any]:
    d = _run(run_id)
    cfg = _config(d)
    ev = _fill_text_scores(d, cfg, _json(d / "eval.json"))
    by_q = _events_by_question(d)
    questions = {}
    for q in sorted(p for p in d.iterdir() if p.is_dir() and not p.is_symlink() and p.name not in NOT_QUESTIONS):
        item: dict[str, Any] = {f.split(".")[0]: _json(q / f) for f in QFILES}
        item.update({f.split(".")[0]: _lines(q / f) for f in QLINES})
        item["events"] = by_q.get(q.name, [])
        questions[q.name] = item
    return {"run_id": d.name, "config": cfg, "questions": questions,
            "events": _lines(d / "events.jsonl", EVENTS_TAIL), "eval": ev}
