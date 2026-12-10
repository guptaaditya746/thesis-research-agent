"""/api/library: what the Papers, Questions and Scores pages read. Read-only.

    GET /api/library/corpora                      [{id, papers, has_facts, question_sets}]  (webis100, grow50 when present)
    GET /api/library/{corpus}/papers              [{id, title, type, year, venue, facts}]
    GET /api/library/{corpus}/papers/{paper}      {id, title, type, year, venue, authors, text, facts: [...]}
    GET /api/library/{corpus}/questions           [{set, questions, types: {type: n}}]
    GET /api/library/{corpus}/questions/{set}     [{qid, question, type, family, kind, tests, answer, facts: [...], ...}]
    GET /api/library/scores/{run}                 {run, questions, arms, per_question, markdown}

The paper text is data/dataset/<corpus>/<paper>/paper.md (the file the answering system reads). The facts, the
question sets and their answer keys come from data/seed/<corpus>/ (the truth): these endpoints are for a person
looking at the corpus. The Ask page and the research agent never call them (the agent reads paper.md only).

A fact is {id, kind, about, measure, on, setting, value, shown, table, spans}; in an answer key also {paper, role}
(role: answer | alternative | pool | near). `spans` are [start, end) pairs of
Python string offsets (code points) into paper.md; the frontend turns them into JavaScript offsets
(frontend/src/lib/offsets.ts). The first 20 papers of webis100 come from an older fact table
(facts-first20.jsonl: "of" / "field", spans as objects); `_fact` reads both layouts.
Scores are runs/research/test/<run>/scores.json and scores.md, written by experiments/research-eval/score.py.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from evqa import paths
from evqa.paths import REPO

from .evqa_papers_api import PAPER_ID, _safe, _title

CORPORA = ("webis100", "grow50")
SCORES = REPO / "runs" / "research" / "test"      # module variable so tests can monkeypatch it
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{0,40}$")
QUESTION_KEYS = ("family", "type", "kind", "tests", "question", "answer", "value", "values", "steps", "reason", "scope",
                 "derived_by", "user_answer", "matches")
ROLES = ("answer", "alternative", "pool", "near")    # of a fact in an answer key; "alternative": another place that answers it too

router = APIRouter(prefix="/library")
_cache: dict[Path, tuple[Any, Any]] = {}          # file -> (mtime, parsed): the fact table is 2 MB


def _read(file: Path) -> Any:
    """A JSON or JSON-lines file, parsed once per change of the file; None when it does not exist."""
    try:
        stamp = file.stat().st_mtime_ns
    except OSError:
        return None
    hit = _cache.get(file)
    if hit and hit[0] == stamp:
        return hit[1]
    text = file.read_text(encoding="utf-8")
    data = [json.loads(line) for line in text.splitlines() if line.strip()] if file.suffix == ".jsonl" else json.loads(text)
    _cache[file] = (stamp, data)
    return data


def _dataset(corpus: str) -> Path:
    root = paths.DATASET / corpus
    if corpus not in CORPORA or not root.is_dir():
        raise HTTPException(404, f"no corpus {corpus!r}")
    return root


def _stamp(*files: Path) -> tuple[int, ...]:
    return tuple(f.stat().st_mtime_ns if f.exists() else 0 for f in files)


def _paper_ids(root: Path) -> list[str]:
    """The papers of a corpus folder. Kept until the folder changes (a paper added or removed): checking 100 files
    on the network disk takes seconds."""
    stamp = _stamp(root)
    hit = _cache.get(root)
    if hit and hit[0] == stamp:
        return hit[1]
    ids = [d.name for d in root.iterdir() if PAPER_ID.match(d.name) and _safe(d / "paper.md")]
    ids.sort(key=lambda p: (len(p), p))                       # P1, P2, ..., P10
    _cache[root] = (stamp, ids)
    return ids


def _fact(f: dict[str, Any], paper: str) -> dict[str, Any]:
    spans = []
    for s in f.get("spans") or []:
        if isinstance(s, dict):
            if s.get("paper", paper) == paper:
                spans.append([s["start"], s["end"]])
        else:
            spans.append([s[0], s[1]])
    where = f.get("where") if isinstance(f.get("where"), dict) else {}
    return {"id": f["id"], "kind": f.get("kind", ""), "about": f.get("about") or f.get("of") or "",
            "measure": f.get("measure") or f.get("field") or "", "on": f.get("on") or "", "setting": f.get("setting") or {},
            "value": str(f.get("value", "")), "shown": str(f.get("shown", f.get("value", ""))),
            "table": where.get("table") or "", "spans": spans}


def _facts(corpus: str) -> dict[str, list[dict[str, Any]]]:
    """Every fact of the corpus by paper (both fact tables)."""
    seed = paths.SEED / corpus
    key = seed / "facts.by-paper"
    stamps = _stamp(seed / "facts-first20.jsonl", seed / "facts.jsonl")
    hit = _cache.get(key)
    if hit and hit[0] == stamps:
        return hit[1]
    out: dict[str, list[dict[str, Any]]] = {}
    for name in ("facts-first20.jsonl", "facts.jsonl"):
        for f in _read(seed / name) or []:
            if f.get("paper") and f.get("id"):
                out.setdefault(f["paper"], []).append(_fact(f, f["paper"]))
    _cache[key] = (stamps, out)
    return out


def _world_papers(corpus: str) -> dict[str, dict[str, Any]]:
    world = _read(paths.SEED / corpus / "world.json")
    return world.get("papers", {}) if isinstance(world, dict) else {}


def _gold_files(corpus: str) -> dict[str, Path]:
    folder = paths.SEED / corpus / "questions"
    return {f.name[:-len(".gold.json")]: f for f in sorted(folder.glob("*.gold.json"))} if folder.is_dir() else {}


@router.get("/corpora", tags=["library"])
def corpora() -> list[dict[str, Any]]:
    out = []
    for c in CORPORA:
        root = paths.DATASET / c
        if root.is_dir():
            seed = paths.SEED / c
            out.append({"id": c, "papers": len(_paper_ids(root)),
                        "has_facts": (seed / "facts.jsonl").is_file(), "question_sets": list(_gold_files(c))})
    return out


@router.get("/scores/{run}", tags=["library"])
def scores(run: str) -> dict[str, Any]:
    folder = SCORES / run
    data = _read(folder / "scores.json") if NAME.match(run) else None
    if not isinstance(data, dict) or "arms" not in data:
        raise HTTPException(404, f"no scores for run {run!r}")
    arms, per_q = {}, {}
    for name, arm in data["arms"].items():
        arms[name] = {k: arm.get(k) for k in ("outcomes", "cost", "median_seconds", "tags", "pool_shown", "by_family")}
        for qid, q in (arm.get("questions") or {}).items():
            row = per_q.setdefault(qid, {"qid": qid, "family": q.get("family", ""), "arms": {}})
            row["arms"][name] = {"outcome": q.get("outcome", ""), "text": q.get("text", ""), "calls": q.get("calls")}
    md = folder / "scores.md"
    return {"run": run, "questions": data.get("questions"), "arms": arms, "per_question": list(per_q.values()),
            "markdown": md.read_text(encoding="utf-8") if md.is_file() else ""}


@router.get("/{corpus}/papers", tags=["library"])
def papers(corpus: str) -> list[dict[str, Any]]:
    root = _dataset(corpus)
    seed = paths.SEED / corpus
    key, stamp = root / "papers.list", _stamp(root, seed / "world.json", seed / "facts-first20.jsonl", seed / "facts.jsonl")
    hit = _cache.get(key)
    if hit and hit[0] == stamp:
        return hit[1]
    world, facts = _world_papers(corpus), _facts(corpus)
    out = []
    for pid in _paper_ids(root):
        w = world.get(pid) or {}
        title = w.get("title") or _title((root / pid / "paper.md").read_text(encoding="utf-8"), pid)
        out.append({"id": pid, "title": title, "type": w.get("type") or "", "year": w.get("year"),
                    "venue": w.get("venue") or "", "facts": len(facts.get(pid, []))})
    _cache[key] = (stamp, out)
    return out


@router.get("/{corpus}/papers/{paper}", tags=["library"])
def paper(corpus: str, paper: str) -> dict[str, Any]:
    root = _dataset(corpus)
    file = root / paper / "paper.md"
    if not PAPER_ID.match(paper) or not _safe(file):
        raise HTTPException(404, f"no paper {paper!r}")
    text = file.read_text(encoding="utf-8")
    w = _world_papers(corpus).get(paper) or {}
    return {"id": paper, "title": w.get("title") or _title(text, paper), "type": w.get("type") or "", "year": w.get("year"),
            "venue": w.get("venue") or "", "authors": w.get("authors") or [], "text": text,
            "facts": _facts(corpus).get(paper, [])}


@router.get("/{corpus}/questions", tags=["library"])
def question_sets(corpus: str) -> list[dict[str, Any]]:
    _dataset(corpus)
    out = []
    for name, file in _gold_files(corpus).items():
        gold = _read(file) or {}
        out.append({"set": name, "questions": len(gold), "types": dict(Counter(g.get("type", "") for g in gold.values()))})
    return out


@router.get("/{corpus}/questions/{name}", tags=["library"])
def questions(corpus: str, name: str) -> list[dict[str, Any]]:
    _dataset(corpus)
    file = _gold_files(corpus).get(name)
    if file is None:
        raise HTTPException(404, f"no question set {name!r}")
    out = []
    for qid, g in (_read(file) or {}).items():
        role = {**{i: "near" for i in g.get("near") or []}, **{i: "pool" for i in g.get("pool_facts") or []},
                **{i: "alternative" for alt in g.get("alternatives") or [] for i in alt},
                **{i: "answer" for i in g.get("answer_facts") or []}}
        facts = [{**_fact({"id": fid, **f}, f.get("paper", "")), "paper": f.get("paper", ""), "role": role.get(fid, "near")}
                 for fid, f in (g.get("facts") or {}).items()]
        facts.sort(key=lambda f: ROLES.index(f["role"]))
        out.append({"qid": qid, **{k: g.get(k) for k in QUESTION_KEYS}, "facts": facts})
    return out
