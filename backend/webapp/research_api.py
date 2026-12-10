"""/api/research/ask: type a question, the research agent (evqa/research) answers it live.

    GET  /api/research/corpus     -> {"corpus": "webis100", "papers": N}   (0: the papers are not on this disk)
    POST /api/research/ask        {"question": "..."}  -> {"id": "..."}
    GET  /api/research/ask/{id}   -> {id, status: queued | running | done | error, seconds, question, result?, error?}

`result` is what `python -m evqa.research` writes per question in its default mode (execute, 8 turns): the same
`investigate(...)` call on the same papers (`load` of evqa/research/__main__.py, domain webis100) and Index.
The papers and the index are built once, on the first ask; jobs wait as "queued" meanwhile. Two jobs run at a
time; the last MAX_JOBS stay in memory and every finished job is also written to runs/research/live/<id>.json, which
GET reads when the id is no longer in memory. Model calls are recorded in runs/research/live/llm-cache.jsonl
unless EVQA_LM_CACHE is set. An agent exception becomes status "error" with one short line, never a traceback.
The POST is guarded like every write (webapp/guard.py: loopback clients only).
"""
from __future__ import annotations

import json
import os
import re
import secrets
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints

from evqa import paths
from evqa.paths import REPO

from .ask_job import scrub, write_json

LIVE = REPO / "runs" / "research" / "live"        # module variables so tests can monkeypatch them
DOMAIN, TURNS, MODE = "webis100", 8, "execute"   # the defaults of `python -m evqa.research`
MAX_JOBS = 50
MAX_TEXT = 1000

router = APIRouter(prefix="/research")
_pool = ThreadPoolExecutor(max_workers=2)
_lock = threading.Lock()                          # guards _jobs
_load_lock = threading.Lock()                     # one load of the papers
_corpus: dict[str, Any] = {}                      # {"docs": ..., "index": ...} after the first ask
_jobs: OrderedDict[str, dict[str, Any]] = OrderedDict()


class AskIn(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TEXT)]


class AskOut(BaseModel):
    id: str


def corpus() -> dict[str, Any]:
    """The papers and the index, built on first use, the way `python -m evqa.research` builds them."""
    with _load_lock:
        if not _corpus:
            from evqa import lm
            from evqa.research.__main__ import load
            from evqa.research.index import Index
            if "EVQA_LM_CACHE" not in os.environ:     # evqa.lm read the variable at import; its cache file is looked up per call
                lm.CACHE_FILE = LIVE / "llm-cache.jsonl"
            docs = load(DOMAIN)
            _corpus.update(docs=docs, index=Index(docs))
    return _corpus


def make_meter(qid: str):
    from evqa.compiler.calls import Meter
    return Meter(f"research/{qid}")


def view(job: dict[str, Any]) -> dict[str, Any]:
    end = job.get("ended") or time.time()
    out = {"id": job["id"], "status": job["status"], "seconds": round(end - job["created"], 1), "question": job["question"]}
    out.update({k: job[k] for k in ("result", "error") if k in job})
    return out


def run(job: dict[str, Any]) -> None:
    try:
        c = corpus()
        job["status"] = "running"
        from evqa.research.agent import Limits, investigate
        job["result"] = json.loads(json.dumps(   # as the command line writes it (default=str)
            investigate(job["id"], job["question"], c["docs"], make_meter(job["id"]), index=c["index"],
                        limits=Limits(turns=TURNS), mode=MODE), ensure_ascii=False, default=str))
        job["status"] = "done"
    except Exception as e:  # noqa: BLE001 - the screen shows one line
        job["error"], job["status"] = scrub(f"{type(e).__name__}: {e}")[:300], "error"
    job["ended"] = time.time()
    write_json(LIVE / f"{job['id']}.json", view(job))


@router.get("/corpus", tags=["research"])
def corpus_info() -> dict[str, Any]:
    """What the Ask page checks before it lets a person ask: the papers the agent reads, counted on disk
    (paper.md files only, nothing of the answer keys). 0 papers: a question would find no evidence."""
    count = len(_corpus["docs"]) if _corpus else sum(1 for _ in (paths.DATASET / DOMAIN).glob("*/paper.md"))
    return {"corpus": DOMAIN, "papers": count}


@router.post("/ask", response_model=AskOut, tags=["research"])
def ask(body: AskIn) -> AskOut:
    job = {"id": time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3), "status": "queued",
           "question": body.question, "created": time.time()}
    with _lock:
        _jobs[job["id"]] = job
        while len(_jobs) > MAX_JOBS:
            _jobs.popitem(last=False)
    _pool.submit(run, job)
    return AskOut(id=job["id"])


@router.get("/ask/{job_id}", tags=["research"])
def get_job(job_id: str) -> dict[str, Any]:
    with _lock:
        job = _jobs.get(job_id)
    if job is not None:
        return view(job)
    path = LIVE / f"{job_id}.json"
    if re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}", job_id) and path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    raise HTTPException(404, f"no research job {job_id!r}")
