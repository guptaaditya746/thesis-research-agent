"""/api/generate: make a collection from a research idea, and watch the generator work (the Generate page).

    GET  /api/generate               {busy: id | null, defaults, limits, jobs: [{id, state, started, idea}]}
    POST /api/generate               {"idea": "...", "papers": 3, "total_budget": 3000000} -> {"id": "ui_20261210_101500"}
    GET  /api/generate/{id}          the progress of a run (any folder under runs/kgbench/, also one started by hand)
    POST /api/generate/{id}/cancel   stop the job started here

POST starts the generator of the paper factory as a background process (webapp/jobs.py; one at a time, 409 when one
runs), exactly as a person would in a shell:

    cd services/paper-factory
    uv run --no-sync python -m paperfactory.kgbench.generate --idea=... --papers 3 --total-budget 3000000 \\
        --out <repo>/runs/kgbench/<id>

Its output goes to runs/kgbench/<id>.log; runs/kgbench/<id>.job.json remembers the pid and the form. `--no-sync`:
the web server never changes an environment. This module calls no model itself.

Progress is read from the files the generator writes (kgbench/generate.py), in the order they appear:

    private/idea.json                       at once
    private/world_draft.json                the first draft of the content plan; then world_review.json
    private/stages/world.json               stage 1 done (plan reviewed and repaired)
    private/stages/briefs.json, papers.json stage 2 done (briefs are built by code in no time, then the papers)
    private/stages/integrity.json           stage 3 done (papers checked and repaired)
    private/stages/qf_candidates.json, qf_gold.json   stage 4 done (questions, then gold)
    private/stages/validated.json           stage 5: questions checked
    public/, private/gold.json, ledger.json, manifest.json   written together at the very end, then the audit
    private/calls.jsonl                     one line per paid model call, appended as it returns (tokens so far)

A crash writes private/manifest.json with status "failed" and the failed stage. The previews shown here (plan,
paper titles, counts) come from private files: this page is the inspection tool, not an answering system.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from evqa.paths import REPO

from . import jobs
from .ask_job import scrub, write_json
from .kgbench_api import _read, _title

RUNS = REPO / "runs" / "kgbench"                  # module variables so tests can monkeypatch them
FACTORY = REPO / "services" / "paper-factory"
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{0,60}$")
DEFAULTS = {"papers": 3, "total_budget": 3_000_000}
LIMITS = {"papers": [2, 6], "total_budget": [200_000, 20_000_000], "idea": 20_000}
# (id, what a person calls it, the stage-cache files that end it)
STAGES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("world", "Plan the content of the papers", ("world",)),
    ("papers", "Write the papers", ("briefs", "papers")),
    ("integrity", "Check and repair the papers", ("integrity",)),
    ("questions", "Write questions and gold answers", ("qf_candidates", "qf_gold")),
    ("validation", "Check the questions, final audit", ("validated",)),
)
FINISHED = ("ok", "development_only", "insufficient_questions", "integrity_failed")
HAND_RUN_SECONDS = 900                             # a run without a job record whose files changed this recently: still working

router = APIRouter(prefix="/generate")
_usage: dict[Path, dict[str, Any]] = {}           # calls.jsonl -> {offset, tokens, calls, cost}: read on, never again from 0


class StartIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idea: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=LIMITS["idea"])]
    papers: int = Field(DEFAULTS["papers"], ge=LIMITS["papers"][0], le=LIMITS["papers"][1])
    total_budget: int = Field(DEFAULTS["total_budget"], ge=LIMITS["total_budget"][0], le=LIMITS["total_budget"][1])


def command(run_id: str, idea: str, papers: int, total_budget: int) -> list[str]:
    """The generator's command line. `--idea=` in one piece: an idea that starts with dashes stays an idea."""
    return ["uv", "run", "--no-sync", "python", "-m", "paperfactory.kgbench.generate", f"--idea={idea}",
            "--papers", str(papers), "--total-budget", str(total_budget), "--out", str(RUNS / run_id)]


def _job_file(run_id: str) -> Path:
    return RUNS / f"{run_id}.job.json"


def _jobs() -> list[dict[str, Any]]:
    try:
        files = sorted(RUNS.glob("*.job.json"), key=lambda f: f.name, reverse=True)
    except OSError:
        return []
    return [j for j in (_read(f) for f in files) if isinstance(j, dict) and "id" in j]


def _running(job: dict[str, Any] | None) -> bool:
    return bool(job) and job.get("state") == "running" and jobs.alive(job.get("pid"), str(job["id"]))


def _busy() -> str | None:
    return next((str(j["id"]) for j in _jobs() if _running(j)), None)


def _tokens(file: Path) -> dict[str, Any]:
    """Tokens (in + out, what the budget counts), calls and cost so far: the new lines of calls.jsonl since last time."""
    seen = _usage.setdefault(file, {"offset": 0, "tokens": 0, "calls": 0, "cost": 0.0})
    try:
        size = file.stat().st_size
    except OSError:
        return {"used": 0, "calls": 0, "cost_usd": 0.0}
    if size < seen["offset"]:
        seen.update(offset=0, tokens=0, calls=0, cost=0.0)
    if size > seen["offset"]:
        with file.open("rb") as f:
            f.seek(seen["offset"])
            chunk = f.read()
        end = chunk.rfind(b"\n") + 1                            # a line still being written waits for the next read
        for line in chunk[:end].splitlines():
            try:
                u = json.loads(line).get("usage") or {}
            except (ValueError, AttributeError):
                continue
            seen["tokens"] += sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                             "cache_read_input_tokens", "output_tokens"))
            seen["calls"] += 1
            seen["cost"] += u.get("cost_usd") or 0
        seen["offset"] += end
    return {"used": seen["tokens"], "calls": seen["calls"], "cost_usd": round(seen["cost"], 4)}


def _mtime(file: Path) -> float | None:
    try:
        return file.stat().st_mtime
    except OSError:
        return None


def _value(root: Path, stage: str) -> Any:
    data = _read(root / "private" / "stages" / f"{stage}.json")
    return data.get("value") if isinstance(data, dict) else None


def _preview(root: Path, stage: str) -> dict[str, Any]:
    """A few facts of a stage's result, as soon as its file exists."""
    if stage == "world":
        w = _value(root, "world")
        if not isinstance(w, dict):
            draft = (root / "private" / "world_draft.json").is_file()
            return {"note": "A first draft of the plan exists. It is being reviewed and repaired."} if draft else {}
        return {"papers": [{"id": p.get("id"), "title": p.get("title"), "year": p.get("year"), "role": p.get("role")}
                           for p in w.get("papers") or [] if isinstance(p, dict)],
                **{k: len(w.get(k) or []) for k in ("propositions", "designs", "measurements", "links")}}
    if stage == "papers":
        texts = _value(root, "papers")
        if not isinstance(texts, dict):
            return {}
        return {"papers": [{"id": pid, "title": _title(md, pid), "words": len(md.split())} for pid, md in texts.items() if isinstance(md, str)]}
    if stage == "integrity":
        value = _value(root, "integrity")
        report = value.get("report") if isinstance(value, dict) else None
        if not isinstance(report, dict):
            return {}
        return {"papers": [{"id": pid, "issues": len(r.get("issues") or []), "left": len(r.get("remaining") or [])}
                           for pid, r in report.items() if isinstance(r, dict)]}
    if stage == "questions":
        cands, gold = _value(root, "qf_candidates"), _value(root, "qf_gold")
        out: dict[str, Any] = {}
        if isinstance(cands, list):
            out["candidates"] = len(cands)
        if isinstance(gold, dict) and isinstance(gold.get("gold"), list):
            out["with_gold"] = len(gold["gold"])
        return out
    value = _value(root, "validated")
    counts = (value.get("report") or {}).get("counts") if isinstance(value, dict) else None
    out = {k: counts.get(k) for k in ("kept", "rejected", "needs_review")} if isinstance(counts, dict) else {}
    public = _read(root / "public" / "questions.json")
    if isinstance(public, list):
        out["released"] = len(public)
    return out


def progress(run_id: str, root: Path, job: dict[str, Any] | None) -> dict[str, Any]:
    """Everything the Generate page shows of one run, from its files (and the job record when the page started it)."""
    priv = root / "private"
    manifest = _read(priv / "manifest.json")
    manifest = manifest if isinstance(manifest, dict) else {}
    status = manifest.get("status")
    running = _running(job)
    idea = _read(priv / "idea.json")
    start_file = _read(RUNS / f"{run_id}.start") if (RUNS / f"{run_id}.start").is_file() else None
    started = (job or {}).get("started") or (start_file if isinstance(start_file, (int, float)) else None) or _mtime(priv / "idea.json")
    # a run started by hand has no job record: it counts as running while its files still change
    touched = max((t for t in (_mtime(priv / "calls.jsonl"), _mtime(priv / "idea.json"), _mtime(priv / "stages")) if t), default=0)
    working = running or (job is None and not manifest and time.time() - touched < HAND_RUN_SECONDS)
    state = ("running" if working else "done" if status in FINISHED else "failed" if status == "failed"
             else "cancelled" if (job or {}).get("state") == "cancelled" else "failed" if job else "unknown")

    by_stage = manifest.get("seconds_by_stage") if isinstance(manifest.get("seconds_by_stage"), dict) else {}
    stages, before, open_seen = [], started, False
    for sid, label, files in STAGES:
        ends = [_mtime(priv / "stages" / f"{f}.json") for f in files]
        # the last stage ends with the manifest: the outputs and the audit are written after its cache file
        if all(e is not None for e in ends) and (sid != "validation" or status in FINISHED):
            st = "done"
        elif open_seen:
            st = "waiting"
        else:                                                   # the first stage without a result
            open_seen = True
            st = "running" if working else "failed" if state == "failed" else "waiting"
        end = max(e for e in ends if e is not None) if all(e is not None for e in ends) else None
        if by_stage and st == "done":
            seconds = sum(float(by_stage.get(f) or 0) for f in files)
        elif st == "done" and end and before:
            seconds = max(0.0, end - before)
        elif st == "running" and before:
            seconds = max(0.0, time.time() - before)
        else:
            seconds = None
        stages.append({"id": sid, "label": label, "state": st, "seconds": round(seconds, 1) if seconds is not None else None,
                       "preview": _preview(root, sid)})
        before = end or before

    ended = _mtime(priv / "manifest.json") or (job or {}).get("ended") or _mtime(RUNS / f"{run_id}.log")
    seconds = (time.time() - started if working and started else manifest.get("seconds") if manifest.get("seconds") is not None
               else ended - started if ended and started else None)
    budget = (job or {}).get("total_budget") or (manifest.get("settings") or {}).get("total_budget")
    return {"id": run_id, "state": state, "status": status, "started": started,
            "seconds": round(float(seconds), 1) if seconds is not None else None,
            "idea": str(idea.get("text", "")) if isinstance(idea, dict) else str((job or {}).get("idea") or ""),
            "papers": (job or {}).get("papers") or (manifest.get("settings") or {}).get("n_papers"),
            "tokens": {**_tokens(priv / "calls.jsonl"), "budget": budget},
            "stages": stages,
            "error": scrub(str(manifest["error"]))[:600] if manifest.get("error") else None,
            "audit": manifest.get("integrity"), "audit_failed": manifest.get("integrity_failed_checks") or [],
            "collection": run_id if status in FINISHED else None,
            "started_here": job is not None, "can_cancel": running,
            "log": jobs.tail(RUNS / f"{run_id}.log")}


@router.get("", tags=["generate"])
def overview() -> dict[str, Any]:
    recent = [{"id": j["id"], "state": "running" if _running(j) else j.get("state") if j.get("state") == "cancelled" else "ended",
               "started": j.get("started"), "idea": str(j.get("idea") or "")[:200]} for j in _jobs()[:10]]
    return {"busy": _busy(), "defaults": DEFAULTS, "limits": LIMITS, "jobs": recent}


@router.post("", tags=["generate"])
def start(body: StartIn) -> dict[str, str]:
    busy = _busy()
    if busy:
        raise HTTPException(409, f"the generator is already working on {busy}: one collection at a time")
    run_id = time.strftime("ui_%Y%m%d_%H%M%S")
    if (RUNS / run_id).exists() or _job_file(run_id).exists():
        raise HTTPException(409, f"a run named {run_id} exists already: try again in a second")
    cmd = command(run_id, body.idea, body.papers, body.total_budget)
    job = {"id": run_id, "state": "running", "started": time.time(), "idea": body.idea, "papers": body.papers,
           "total_budget": body.total_budget, "cwd": str(FACTORY), "cmd": cmd}
    job["pid"] = jobs.start(cmd, FACTORY, RUNS / f"{run_id}.log")
    write_json(_job_file(run_id), job)
    return {"id": run_id}


def _known(run_id: str) -> tuple[Path, dict[str, Any] | None]:
    job = _read(_job_file(run_id)) if ID.match(run_id) else None
    job = job if isinstance(job, dict) else None
    root = RUNS / run_id
    if not ID.match(run_id) or (job is None and not (root / "private").is_dir()):
        raise HTTPException(404, f"no generation run {run_id!r}")
    return root, job


@router.get("/{run_id}", tags=["generate"])
def get(run_id: str) -> dict[str, Any]:
    root, job = _known(run_id)
    return progress(run_id, root, job)


@router.post("/{run_id}/cancel", tags=["generate"])
def cancel(run_id: str) -> dict[str, Any]:
    root, job = _known(run_id)
    if job is None or not _running(job):
        raise HTTPException(409, f"{run_id} is not running")
    jobs.stop(job.get("pid"), run_id)
    job.update(state="cancelled", ended=time.time())
    write_json(_job_file(run_id), job)
    return progress(run_id, root, job)
