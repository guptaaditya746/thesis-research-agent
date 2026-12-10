"""/api/paper/write: watch one made-up paper being written live (code makes the world, Haiku writes around the numbers).

    POST /api/paper/write        {"seed": 7}  (seed optional)  -> {"id": "..."}
    GET  /api/paper/write/{id}   -> {id, status: queued | running | done | error, seconds, stage, events, result?, error?}

One job = `world.build(seed, lines=1)` of services/paper-factory/src/paperfactory/grow (a brand-new research line of
five papers, P21..P25, every number made by code) and ONE paper of it, the line's first method paper, written by
`write.write_paper` exactly as `python -m paperfactory.grow write` writes it: Haiku through the Claude CLI
(`claude(...)` of grow/__main__.py), its replies kept in the job folder. The writer never types a digit; this module
only watches. `write_paper`'s optional progress callback turns each real stage boundary into one plain event:

    world      code made the world, which paper is written
    writing    a write call for a group of sections, a repair call, a section rewritten on its own
    checking   what the code check found, what the repair fixed, sentences cut by code, sections code wrote itself,
               the numbers and tables filled in and whether each stands where planned
    verifying  the separate reader call and the sentences it cut
    done       the paper is finished

One job at a time (a second POST meanwhile gets 409); the last MAX_JOBS stay in memory. A job writes only into
runs/story-live/papers/<id>/: calls.jsonl (model replies), paper.md, world.json, facts.jsonl, report.json, job.json.
PAPER_WRITE_FAKE=1 uses the grower's fake writer (`--fake`: plain code sentences, no model). An exception becomes
status "error" with one short line, never a traceback. The POST is guarded like every write (webapp/guard.py).
`result` is the story bundle's paper object (frontend/public/story/SCHEMA.md, papers/<P>.json), built by
`paper_object` of experiments/research-eval/export_story.py: fact spans in JavaScript (UTF-16) offsets. The
research line and the titles of its five papers are in the data of the first event; the whole world is world.json.
"""
from __future__ import annotations

import importlib.util
import json
import os
import secrets
import sys
import threading
import time
from collections import OrderedDict
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from repo_paths import REPO

from .ask_job import scrub, write_json

PF = REPO / "services" / "paper-factory" / "src" / "paperfactory"
LIVE = REPO / "runs" / "story-live" / "papers"    # module variables so tests can monkeypatch them
FAKE = os.environ.get("PAPER_WRITE_FAKE") == "1"
MAX_JOBS = 20


def _load_grow():
    """paperfactory.grow from the submodule by file path (stdlib only; the package is not installed in this venv)."""
    if "paperfactory" not in sys.modules:
        spec = importlib.util.spec_from_file_location("paperfactory", PF / "__init__.py",
                                                      submodule_search_locations=[str(PF)])
        mod = importlib.util.module_from_spec(spec)
        sys.modules["paperfactory"] = mod
        spec.loader.exec_module(mod)
    from paperfactory.grow import __main__ as cli, world, write
    return cli, world, write


def _load_story():
    """export_story.paper_object: the story bundle's papers/<P>.json built from raw pieces (one definition)."""
    spec = importlib.util.spec_from_file_location("export_story", REPO / "experiments/research-eval/export_story.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["export_story"] = mod
    spec.loader.exec_module(mod)
    return mod.paper_object


cli, world_, write_ = _load_grow()
paper_object = _load_story()

router = APIRouter(prefix="/paper")
_lock = threading.Lock()                          # guards _jobs and the one-job rule
_jobs: OrderedDict[str, dict[str, Any]] = OrderedDict()


class WriteIn(BaseModel):
    seed: int | None = Field(default=None, ge=0, le=2**31)


class WriteOut(BaseModel):
    id: str


def make_world(seed: int):
    return world_.build(seed=seed, lines=1, avoid=cli.old_names())


def note(job: dict[str, Any], stage: str, text: str, data: dict[str, Any] | None = None) -> None:
    ev = {"t": round(time.time() - job["created"], 1), "stage": stage, "text": text}
    if data:
        ev["data"] = data
    job["stage"] = stage
    job["events"].append(ev)


def head(h: str) -> str:
    return h.lstrip("# ")


def span(sections: list[str]) -> str:
    return f"section {head(sections[0])}" if len(sections) == 1 else \
        f"sections {head(sections[0])} to {head(sections[-1])}"


def on_step(job: dict[str, Any], step: str, d: dict[str, Any]) -> None:
    """One event per stage boundary of write.write_paper (see write.tell)."""
    call = f"(call {job['calls'] + 1})"
    if step == "write":
        note(job, "writing", f"writing {span(d['sections'])} {call}" if d["model"] else
             f"code writes {span(d['sections'])} as plain sentences (fake writer, no model call)", d)
    elif step == "check":
        p = d["problems"]
        note(job, "checking", f"check found {len(p)} problem{'s' * (len(p) != 1)}: {p[0][:160]}" if p else
             f"check passed {span(d['sections'])} with no problems", d)
    elif step == "repair":
        note(job, "writing", f"asking for a repair of {span(d['sections'])} {call}", d)
    elif step == "repaired":
        note(job, "checking", f"after the repair {span(d['failing'])} still fail{'s' * (len(d['failing']) == 1)}"
             if d["failing"] else "the repair fixed every problem", d)
    elif step == "cut":
        note(job, "checking", f"code cut unplanned sentences from section {head(d['section'])}; it now passes", d)
    elif step == "alone":
        note(job, "writing", f"section {head(d['section'])} is rewritten on its own", d)
    elif step == "fallback":
        note(job, "checking", f"section {head(d['section'])} failed twice; code writes it as plain sentences", d)
    elif step == "verify":
        note(job, "verifying", f"a separate reader checks the paper against its {d['planned']} planned statements {call}", d)
    elif step == "verified":
        note(job, "verifying", f"verifier flagged {d['flagged']} sentence{'s' * (d['flagged'] != 1)} and cut "
             f"{len(d['cut'])}", d)
    elif step == "assembled":
        bad = d["unplaced"]
        note(job, "checking", f"code filled in {d['numbers']} numbers, {d['tables']} tables and {d['figures']} figure"
             f"{'s' * (d['figures'] != 1)}; "
             + (f"{len(bad)} numbers are NOT where planned" if bad else "every number stands where planned"), d)


def counted(ask, job: dict[str, Any]):
    def call(prompt: str) -> str:
        out = ask(prompt)
        job["calls"] += 1
        return out
    return call


def run(job: dict[str, Any]) -> None:
    folder = LIVE / job["id"]
    folder.mkdir(parents=True, exist_ok=True)
    try:
        job["status"] = "running"
        w = make_world(job["seed"])
        pid = w.lines[0]["papers"]["method1"]
        p = w.papers[pid]
        mine = [f for f in w.facts if f["paper"] == pid]
        note(job, "world", f"code made a world: 1 research line, {len(w.papers)} papers, {len(w.facts)} numbers, "
             f"{len(w.tables)} tables", {"seed": job["seed"], "line": w.lines[0], "papers": {k: v["title"] for k, v in w.papers.items()}})
        note(job, "world", f"paper {pid} will be written: \"{p['title']}\", {len(p['sections'])} sections in "
             f"{len(write_.chunks(p))} groups, {len(mine)} planted numbers "
             f"({sum(1 for f in mine if f['printed'])} printed, the rest only drawn in figures)", {"paper": pid})
        ask = write_.fake_ask if FAKE else counted(cli.claude(folder / "calls.jsonl"), job)
        r = write_.write_paper(w, pid, ask, lambda step, d: on_step(job, step, d))
        wd = {"format": "grow-1", "seed": job["seed"], "writer": "fake" if FAKE else cli.MODEL,
              "prompts": write_.VERSION, "lines": w.lines, "papers": w.papers, "tables": w.tables,
              "figures": w.figures, "entities": w.entities}
        (folder / "paper.md").write_text(r["text"], encoding="utf-8")
        write_json(folder / "world.json", wd)
        (folder / "facts.jsonl").write_text("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in mine),
                                            encoding="utf-8")
        write_json(folder / "report.json", {k: v for k, v in r.items() if k != "text"})
        job["result"] = paper_object(pid, r["text"], mine, wd, r["log"])
        job["status"] = "done"
        note(job, "done", f"paper {pid} done: {r['words']} words, {r['calls']} model calls, {len(r['fallback'])} "
             f"sections written by code, {round(time.time() - job['created'])} s")
    except Exception as e:  # noqa: BLE001 - the screen shows one line
        job["error"], job["status"] = scrub(f"{type(e).__name__}: {e}")[:300], "error"
    job["ended"] = time.time()
    write_json(folder / "job.json", view(job))


def view(job: dict[str, Any]) -> dict[str, Any]:
    end = job.get("ended") or time.time()
    out = {"id": job["id"], "status": job["status"], "seconds": round(end - job["created"], 1),
           "stage": job["stage"], "events": list(job["events"])}
    out.update({k: job[k] for k in ("result", "error") if k in job})
    return out


@router.post("/write", response_model=WriteOut, tags=["paper"])
def write(body: WriteIn) -> WriteOut:
    seed = secrets.randbelow(10**6) if body.seed is None else body.seed
    job = {"id": time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3), "status": "queued", "seed": seed,
           "created": time.time(), "stage": "world", "events": [], "calls": 0}
    with _lock:
        busy = [j["id"] for j in _jobs.values() if j["status"] in ("queued", "running")]
        if busy:
            raise HTTPException(409, f"a paper is being written right now (job {busy[0]}); wait until it is done")
        _jobs[job["id"]] = job
        while len(_jobs) > MAX_JOBS:
            _jobs.popitem(last=False)
    threading.Thread(target=run, args=(job,), daemon=True).start()
    return WriteOut(id=job["id"])


@router.get("/write/{job_id}", tags=["paper"])
def get_job(job_id: str) -> dict[str, Any]:
    with _lock:
        job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(404, f"no paper job {job_id!r}")
    return view(job)
