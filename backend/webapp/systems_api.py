"""/api/systems: run the answering systems (N, PaperQA2) on collections and score them (the Run systems page).

    GET  /api/systems                    {busy: id | null, pqa: {available, slurm_job, reason}, defaults, jobs: [...]}
    POST /api/systems/runs               {"collections": [...], "questions": {collection: [ids]} | null,
                                          "systems": ["N", "PaperQA2"]} -> {"id": "run_20261210_101500"}
    GET  /api/systems/runs/{id}          the progress: steps, every question per system, tokens, time
    POST /api/systems/runs/{id}/cancel   stop the job

POST writes runs/kgbench/eval/<id>/request.json and starts experiments/kgbench-eval/run_eval.py on it as a background
process (webapp/jobs.py; one at a time, 409 when one runs). That script is the pipeline of
runs/kgbench/heldout_eval/scripts: build the library, run N (evqa.research (redesigned System N, autonomous), Haiku) and
PaperQA2 (Claude gateway on 127.0.0.1:4199, MiniLM embedding on the GPU of the Slurm job, never on a CPU), then
adapt and score with thesis-scorer. This module calls no model and no system itself.

**What the systems get:** the library's public/ folder only: the papers of the picked collections and the question
texts. Gold, ledger and manifest stay where they are; the scorer reads the gold after the systems are done.

PaperQA2 needs the Slurm job (WEBAPP_SLURM_JOB, default 12195). `squeue` is asked whether it runs; when it does
not, the page says so and a request for PaperQA2 gets 409.

Progress is read from the files of the run (the layout of heldout_eval/full, so the Evaluation page finds the result
by its own rules, as evaluation "<id>"):

    job.json                              the script's record: state and steps (library, N, PaperQA2, score)
    lib/public/questions.jsonl            the questions asked (ids like H03_Q01); lib/private/collections.json: H03 -> folder
    N/answers/<qid>.json                  an answer of N, written when the question is done
    pqa/shard<i>/answers/<qid>.json       an answer of PaperQA2 (copied to pqa/answers at the end); q<i>.jsonl: the shard's order
    scores/<key>.<N|pqa>.json             the score report of one collection and system

A question is queued, running, answered, error or scored. "running" is worked out, not recorded: N works on its
first `parallel` unanswered questions in file order, each PaperQA2 shard on its first unanswered one.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from evqa.paths import REPO

from . import jobs
from .ask_job import scrub, write_json
from .kgbench_api import _questions, _read, raw_view

RUNS = REPO / "runs" / "kgbench"                  # module variables so tests can monkeypatch them
EVALS = RUNS / "eval"
SCRIPT = REPO / "experiments" / "kgbench-eval" / "run_eval.py"
SLURM_JOB = os.environ.get("WEBAPP_SLURM_JOB") or "12195"
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{0,60}$")
READY = ("ok", "development_only", "insufficient_questions", "integrity_failed")
DIRS = {"N": "N", "PaperQA2": "pqa"}
DEFAULTS = {"parallel": 10, "shards": 4}
PREVIEW = 600                                     # characters of an answer in the progress list
GPU_SECONDS = 20.0

router = APIRouter(prefix="/systems")
_gpu: dict[str, Any] = {}                         # the last answer of squeue, kept for GPU_SECONDS
_cells: dict[Path, tuple[int, dict[str, Any]]] = {}   # answer file -> (mtime, the few fields shown): records are big


class RunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    collections: list[str] = Field(min_length=1, max_length=30)
    questions: dict[str, list[str]] | None = None
    systems: list[Literal["N", "PaperQA2"]] = Field(min_length=1, max_length=2)


def gpu_job() -> dict[str, Any]:
    """Does the Slurm job whose GPU PaperQA2 uses still run? (squeue, asked at most every GPU_SECONDS)"""
    if _gpu and time.monotonic() - _gpu["at"] < GPU_SECONDS:
        return _gpu["value"]
    try:
        out = subprocess.run(["squeue", "-j", SLURM_JOB, "-h", "-o", "%T"], capture_output=True, text=True, timeout=15)
        state = out.stdout.strip().splitlines()[0] if out.returncode == 0 and out.stdout.strip() else ""
        reason = "" if state == "RUNNING" else (f"Slurm job {SLURM_JOB} is {state.lower()}, not running." if state
                                                 else f"Slurm job {SLURM_JOB} is gone.")
    except (OSError, subprocess.TimeoutExpired) as e:
        state, reason = "", f"Could not ask Slurm about job {SLURM_JOB} ({type(e).__name__})."
    value = {"slurm_job": SLURM_JOB, "available": state == "RUNNING",
             "reason": reason and reason + " PaperQA2 needs its GPU for the embedding, so it is switched off."}
    _gpu.update(at=time.monotonic(), value=value)
    return value


def command(run_dir: Path) -> list[str]:
    return [sys.executable, str(SCRIPT), str(run_dir)]


def _meta(run_dir: Path) -> dict[str, Any]:
    data = _read(run_dir / "webapp.json")
    return data if isinstance(data, dict) else {}


def _running(run_dir: Path) -> bool:
    meta = _meta(run_dir)
    return meta.get("state") == "running" and jobs.alive(meta.get("pid"), run_dir.name)


def _runs() -> list[Path]:
    try:
        return sorted((d for d in EVALS.iterdir() if d.is_dir() and ID.match(d.name) and (d / "request.json").is_file()),
                      key=lambda d: d.name, reverse=True)
    except OSError:
        return []


def _busy() -> str | None:
    return next((d.name for d in _runs() if _running(d)), None)


def _state(run_dir: Path) -> str:
    meta, job = _meta(run_dir), _read(run_dir / "job.json")
    if _running(run_dir):
        return "running"
    if meta.get("state") == "cancelled":
        return "cancelled"
    state = job.get("state") if isinstance(job, dict) else None
    return state if state in ("done", "failed", "cancelled") else "failed"        # ended without saying how


def _ls(folder: Path) -> set[str]:
    try:
        return {e.name for e in os.scandir(folder) if e.name.endswith(".json") and not e.name.endswith(".record.json")}
    except OSError:
        return set()


def _lines(file: Path) -> list[dict[str, Any]]:
    try:
        text = file.read_text(encoding="utf-8")
    except OSError:
        return []
    out = []
    for line in text.splitlines():
        try:
            q = json.loads(line)
        except ValueError:
            continue
        if isinstance(q, dict) and "qid" in q:
            out.append(q)
    return out


def _answer(file: Path, system: str) -> dict[str, Any]:
    """One raw answer record as the progress list shows it: text (shortened), time, tokens, error."""
    try:
        stamp = file.stat().st_mtime_ns
    except OSError:
        stamp = 0
    hit = _cells.get(file)
    if hit and hit[0] == stamp:
        return dict(hit[1])
    try:
        r = json.loads(file.read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        r = None
    r = r if isinstance(r, dict) else {}
    if system == "N":
        v = raw_view(r)
        failed = v["status"] == "error" or bool(v["error"])
        text, tokens, error = (None if failed else v["text"]), v["tokens"], (v["error"] or "error") if failed else None
        extra = {k: v[k] for k in ("status", "termination", "evidence", "llm_calls", "tool_calls")}
        r = {**r, "seconds": v["seconds"]}
    else:
        extra = {}
        text = r.get("answer")
        used = r.get("tokens") if isinstance(r.get("tokens"), dict) else None
        tokens = (used.get("prompt") or 0) + (used.get("completion") or 0) if used else None
        error = str(r["error"]) if r.get("error") else None if isinstance(text, str) else "no answer"
    text = text if isinstance(text, str) else None
    cell = {"state": "error" if error else "answered", "answer": text[:PREVIEW] if text else None, "more": bool(text and len(text) > PREVIEW),
            "error": scrub(error)[:300] if error else None, "tokens": tokens,
            "seconds": r.get("seconds") if isinstance(r.get("seconds"), (int, float)) else None, **extra}
    _cells[file] = (stamp, cell)
    return dict(cell)


def progress(run_dir: Path) -> dict[str, Any]:
    """Everything the Run systems page shows of one run, read from its files."""
    req = _read(run_dir / "request.json")
    req = req if isinstance(req, dict) else {}
    job = _read(run_dir / "job.json")
    job = job if isinstance(job, dict) else {}
    meta = _meta(run_dir)
    state = _state(run_dir) if meta else (job.get("state") or "unknown")
    steps = job.get("steps") if isinstance(job.get("steps"), dict) else {}
    systems = [s for s in ("N", "PaperQA2") if s in (req.get("systems") or list(DIRS))]
    lib = run_dir / "lib"
    asked = _lines(lib / "public" / "questions.jsonl")
    mapping = _read(lib / "private" / "map.json")
    where = mapping.get("questions") if isinstance(mapping, dict) and isinstance(mapping.get("questions"), dict) else {}
    names = _read(lib / "private" / "collections.json")
    status = _read(lib / "private" / "status.json")
    if not isinstance(names, dict):                              # an evaluation made by the heldout_eval scripts
        names = {cid: f"heldout_{cid}" for cid in (status if isinstance(status, dict) else {})}

    files: dict[str, dict[str, Path]] = {}                       # system -> qid -> answer file
    for s in systems:
        d = run_dir / DIRS[s]
        found = {n[:-5]: d / "answers" / n for n in _ls(d / "answers")}
        if s == "PaperQA2":
            try:
                shards = sorted(x for x in d.iterdir() if x.is_dir() and re.fullmatch(r"shard\d+", x.name))
            except OSError:
                shards = []
            for shard in shards:
                for n in _ls(shard / "answers"):
                    found.setdefault(n[:-5], shard / "answers" / n)
        files[s] = found

    working: dict[str, set[str]] = {}                            # system -> the questions it is on right now
    for s in systems:
        if state != "running" or (steps.get(s) or {}).get("state") != "running":
            working[s] = set()
        elif s == "N":
            todo = [q["qid"] for q in asked if q["qid"] not in files[s]]
            working[s] = set(todo[:int(req.get("parallel") or DEFAULTS["parallel"])])
        else:
            n = int(req.get("shards") or DEFAULTS["shards"])
            lists = [[q["qid"] for q in _lines(run_dir / "pqa" / f"q{i}.jsonl")] for i in range(n)]
            working[s] = {next((q for q in qs if q not in files[s]), "") for qs in lists} - {""}

    reports: dict[tuple[str, str], Any] = {}
    rows = []
    totals = {s: {"answered": 0, "errors": 0, "scored": 0, "complete": 0, "tokens": 0, "seconds": 0.0} for s in systems}
    for q in asked:
        qid = q["qid"]
        place = where.get(qid) if isinstance(where.get(qid), dict) else {}
        cid, orig = place.get("collection", qid.split("_", 1)[0]), place.get("orig", qid.split("_", 1)[-1])
        row: dict[str, Any] = {"qid": qid, "collection": names.get(cid, cid), "id": orig, "question": q.get("question", ""), "systems": {}}
        for s in systems:
            total = totals[s]
            file = files[s].get(qid)
            if file is None:
                ended = (steps.get(s) or {}).get("state") in ("done", "failed") or state != "running"
                row["systems"][s] = {"state": "running" if qid in working[s] else "missing" if ended else "queued"}
                continue
            cell = _answer(file, s)
            total["answered" if cell["state"] == "answered" else "errors"] += 1
            total["tokens"] += cell["tokens"] or 0
            total["seconds"] += cell["seconds"] or 0
            key = (cid, s)
            if key not in reports:
                reports[key] = _read(run_dir / "scores" / f"{cid}.{DIRS[s]}.json")
            scored = ((reports[key] or {}).get("questions") or {}).get(orig) if isinstance(reports[key], dict) else None
            if isinstance(scored, dict) and scored.get("scorable") and isinstance(scored.get("answer"), dict):
                found, judged = scored.get("retrieval") or {}, scored["answer"]
                cell.update(state="scored", score={
                    "rubric_complete": judged.get("rubric_complete"), "claim_coverage": judged.get("claim_coverage"),
                    "caveat_coverage": judged.get("caveat_coverage"), "paper_pass": found.get("paper_pass"),
                    "find_recall": found.get("find_recall")})
                total["scored"] += 1
                total["complete"] += bool(judged.get("rubric_complete"))
            row["systems"][s] = cell
        rows.append(row)
    for total in totals.values():
        total["seconds"] = round(total["seconds"], 1)

    started = meta.get("started") or job.get("started")
    ended = job.get("ended") or meta.get("ended")
    now = time.time()
    order = ["library", *systems, "score"]
    return {"id": run_dir.name, "state": state, "started": started,
            "seconds": round((now if state == "running" else ended or now) - started, 1) if started else None,
            "systems": systems, "collections": [{"key": cid, "run": run} for cid, run in names.items()] or
            [{"key": "", "run": r} for r in req.get("collections") or []],
            "picked": {r: len(ids) for r, ids in (req.get("questions") or {}).items()},
            "steps": [{"id": name, "state": (steps.get(name) or {}).get("state", "waiting"),
                       "seconds": round(((steps[name].get("ended") or (now if state == "running" else steps[name]["started"]))
                                         - steps[name]["started"]), 1) if name in steps and steps[name].get("started") else None,
                       "error": scrub(str(steps[name]["error"]))[:400] if name in steps and steps[name].get("error") else None,
                       "note": (steps.get(name) or {}).get("note")} for name in order],
            "scored_on": job.get("scored_on"), "totals": {"questions": len(rows), "systems": totals}, "questions": rows,
            "can_cancel": state == "running" and bool(meta), "log": jobs.tail(run_dir / "run_eval.log", lines=12)}


@router.get("", tags=["systems"])
def overview() -> dict[str, Any]:
    recent = []
    for d in _runs()[:10]:
        req = _read(d / "request.json")
        req = req if isinstance(req, dict) else {}
        recent.append({"id": d.name, "state": _state(d), "started": _meta(d).get("started"),
                       "collections": req.get("collections") or [], "systems": req.get("systems") or []})
    return {"busy": _busy(), "pqa": gpu_job(), "defaults": DEFAULTS, "jobs": recent}


def _check(body: RunIn) -> dict[str, Any]:
    """The request as run_eval.py reads it; 400 with the reason when it cannot be run."""
    if len(set(body.collections)) != len(body.collections) or len(set(body.systems)) != len(body.systems):
        raise HTTPException(400, "a collection or a system is named twice")
    picked = body.questions or {}
    if set(picked) - set(body.collections):
        raise HTTPException(400, f"questions are picked for a collection that is not in the run: {sorted(set(picked) - set(body.collections))}")
    for run in body.collections:
        root = RUNS / run
        manifest = _read(root / "private" / "manifest.json") if ID.match(run) else None
        if not isinstance(manifest, dict):
            raise HTTPException(400, f"no finished collection {run!r}")
        if manifest.get("status") not in READY:
            raise HTTPException(400, f"collection {run!r} is not finished (status {manifest.get('status')})")
        own = {q["id"] for q in _questions(root) or []}
        if not own:
            raise HTTPException(400, f"collection {run!r} has no questions")
        if run in picked and (not picked[run] or set(picked[run]) - own):
            raise HTTPException(400, f"collection {run!r}: pick at least one of its own questions")
    return {"collections": body.collections, "questions": picked or None, "systems": list(body.systems),
            "parallel": DEFAULTS["parallel"], "shards": DEFAULTS["shards"], "slurm_job": SLURM_JOB}


@router.post("/runs", tags=["systems"])
def start(body: RunIn) -> dict[str, str]:
    request = _check(body)
    busy = _busy()
    if busy:
        raise HTTPException(409, f"the systems are already running ({busy}): one run at a time")
    if "PaperQA2" in body.systems and not gpu_job()["available"]:
        raise HTTPException(409, gpu_job()["reason"])
    run_dir = EVALS / time.strftime("run_%Y%m%d_%H%M%S")
    if run_dir.exists():
        raise HTTPException(409, f"a run named {run_dir.name} exists already: try again in a second")
    write_json(run_dir / "request.json", request)
    pid = jobs.start(command(run_dir), REPO, run_dir / "run_eval.log")
    write_json(run_dir / "webapp.json", {"id": run_dir.name, "pid": pid, "started": time.time(), "state": "running",
                                         "cmd": command(run_dir)})
    return {"id": run_dir.name}


def _dir(run_id: str) -> Path:
    run_dir = EVALS / run_id
    if not ID.match(run_id) or not (run_dir / "request.json").is_file():
        raise HTTPException(404, f"no systems run {run_id!r}")
    return run_dir


@router.get("/runs/{run_id}", tags=["systems"])
def get(run_id: str) -> dict[str, Any]:
    return progress(_dir(run_id))


@router.post("/runs/{run_id}/cancel", tags=["systems"])
def cancel(run_id: str) -> dict[str, Any]:
    run_dir = _dir(run_id)
    if not _running(run_dir):
        raise HTTPException(409, f"{run_id} is not running")
    meta = _meta(run_dir)
    jobs.stop(meta.get("pid"), run_id)
    write_json(run_dir / "webapp.json", {**meta, "state": "cancelled", "ended": time.time()})
    return progress(run_dir)
