"""/api/evqa/ask: the Workbench Ask pane. A person runs evqa on one question, one job at a time.

    GET  /api/evqa/ask/questions/{domain}  the domain's questions as the pipeline sees them (qid, question, the
                                           intent card answers, has_gold); no gold values
    POST /api/evqa/ask/spec    {domain, qid} or {domain, question}   -> the job: builds a draft Spec in a new run folder
    POST /api/evqa/ask/lock    {run_id, answers: {point: text}, constraints: {slot: value}}   -> the job: locks the Spec
                               and runs Find -> Extract -> Answer (and the score, when the question has gold)
    GET  /api/evqa/ask/job     the current or last job: state, kind, run_id, qid, step progress from events.jsonl,
                               the draft (spec job), the score (run job), an error line
    POST /api/evqa/ask/cancel  stops the running job (its process group); finished steps stay on disk

409 when a job is already running (spec and lock both start one), 404 for an unknown domain, question or run,
422 for a bad body. Jobs run as `python -m webapp.ask_job <run_dir>` (webapp/ask_job.py), through the code of
`evqa run`, with the settings of configs/evqa/webis-practice-evqa.yaml (Claude Haiku) in presentation mode, writing a normal run folder runs/evqa/ask-<domain>-<time>-<hash>.
The writes are guarded like every POST (webapp/guard.py: loopback clients only). No response holds the job's
environment or its log.
"""
from __future__ import annotations

import json
import os
import secrets
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from evqa import scoring
from evqa.paths import DATASET, REPO

from . import ask_job

RUNS_ROOT = REPO / "runs" / "evqa"                       # module variables so tests can monkeypatch them
TEMPLATE = REPO / "configs" / "evqa" / "webis-practice-evqa.yaml"
STEPS = ("spec", "find", "extract", "link", "answer")
MAX_ANSWERS = 3                                          # evqa/spec/build.py MAX_QUESTIONS
MAX_TEXT = 1000

router = APIRouter(prefix="/evqa/ask")
_lock = threading.Lock()
_job: dict[str, Any] = {"proc": None, "run_id": ""}      # the one job this server started (or the last one)


class SpecIn(BaseModel):
    domain: str
    qid: str = ""
    question: str = Field("", max_length=MAX_TEXT)


class LockIn(BaseModel):
    run_id: str
    answers: dict[str, str] = {}
    constraints: dict[str, str] = {}


# ---------------------------------------------------------------- questions
def _domain(domain: str) -> str:
    if not domain.isidentifier() or not (DATASET / domain / "questions").is_dir():
        raise HTTPException(404, f"no questions for domain {domain!r}")
    return domain


def _records(domain: str) -> list[dict[str, Any]]:
    """Every split's questions, pipeline view (qid, question, intent card answers) plus its split and has_gold."""
    from evqa import corpus
    out = []
    for split in ("practice", "test"):
        if (DATASET / domain / "questions" / f"{split}.jsonl").is_file():
            out += [{**q, "split": split, "has_gold": scoring.has_gold(domain, q["qid"])}
                    for q in corpus.questions(domain, split)]
    return out


@router.get("/questions/{domain}")
def questions(domain: str) -> list[dict[str, Any]]:
    return _records(_domain(domain))


# ---------------------------------------------------------------- jobs
def _run_dir(run_id: str) -> Path:
    d = RUNS_ROOT / run_id
    if not (run_id.startswith("ask-") and "/" not in run_id and ".." not in run_id and d.is_dir()
            and (d / ask_job.ASK_DIR / ask_job.JOB).is_file()):
        raise HTTPException(404, f"no Ask run {run_id!r}")
    return d


def _alive(pid: Any) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def running() -> bool:
    """True while the job this server started has not ended (a job of an earlier server is checked by its pid)."""
    proc = _job["proc"]
    if proc is not None:
        return proc.poll() is None
    if not _job["run_id"]:          # a fresh server: take the newest Ask run folder, if any, as the last job
        found = sorted(RUNS_ROOT.glob(f"ask-*/{ask_job.ASK_DIR}/{ask_job.STATUS}"), key=lambda p: p.stat().st_mtime)
        if not found:
            return False
        _job["run_id"] = found[-1].parents[1].name
    st = ask_job.read_json(RUNS_ROOT / _job["run_id"] / ask_job.ASK_DIR / ask_job.STATUS) or {}
    return st.get("state") == "running" and _alive(st.get("pid"))


def launch(run_dir: Path) -> subprocess.Popen:
    """Start the worker in its own process group (so Cancel stops it and anything it started)."""
    log = (run_dir / ask_job.ASK_DIR / ask_job.LOG).open("ab")
    backend = Path(ask_job.__file__).resolve().parents[1]
    env = {**os.environ, "EVQA_QUIET": "1", "PYTHONPATH": os.pathsep.join(
        p for p in (str(backend), os.environ.get("PYTHONPATH", "")) if p)}
    return subprocess.Popen([sys.executable, "-m", "webapp.ask_job", str(run_dir)], cwd=REPO, env=env,
                            stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)


def _start(run_dir: Path, job: dict[str, Any]) -> dict[str, Any]:
    ask_job.write_json(run_dir / ask_job.ASK_DIR / ask_job.JOB, job)
    ask_job.write_json(run_dir / ask_job.ASK_DIR / ask_job.STATUS,
                       {"state": "starting", "kind": job["kind"], "queued": time.time()})
    _job["proc"], _job["run_id"] = launch(run_dir), run_dir.name
    return status()


def _busy() -> None:
    if running():
        raise HTTPException(409, f"a job is already running ({_job['run_id']}); wait for it or cancel it")


def _config(domain: str, split: str, qid: str, stamp: str) -> dict[str, Any]:
    from evqa.contracts import RunConfig
    raw = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8")) or {}
    raw.update(name=f"ask-{domain}-{stamp}", domain=domain, mode="presentation", split=split, questions=[qid])
    return RunConfig.model_validate(raw).model_dump(mode="json")


@router.post("/spec")
def start_spec(body: SpecIn) -> dict[str, Any]:
    domain = _domain(body.domain)
    if body.qid:
        rec = next((q for q in _records(domain) if q["qid"] == body.qid), None)
        if rec is None:
            raise HTTPException(404, f"no question {body.qid!r} in {domain!r}")
        qid, text, split = rec["qid"], rec["question"], rec["split"]
    else:
        text = " ".join(body.question.split())
        if not text:
            raise HTTPException(422, "pick a question or type one")
        qid, split = f"ASK-{secrets.token_hex(3)}", "test"
    with _lock:
        _busy()
        cfg = _config(domain, split, qid, time.strftime("%Y%m%d-%H%M%S"))
        from evqa.contracts import RunConfig
        run_dir = RUNS_ROOT / RunConfig.model_validate(cfg).run_id()
        (run_dir / ask_job.ASK_DIR).mkdir(parents=True, exist_ok=True)
        (run_dir / "config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
        return _start(run_dir, {"kind": "spec", "qid": qid, "question": text, "config": cfg})


def _clean(d: dict[str, str], what: str) -> dict[str, str]:
    out = {}
    for k, v in d.items():
        k, v = k.strip(), " ".join(str(v).split())
        if not k or not v:
            continue
        if not k.replace("_", "").isalnum() or len(k) > 40 or len(v) > MAX_TEXT:
            raise HTTPException(422, f"{what} {k!r}: use a short name of letters, digits and _ and a short value")
        out[k] = v
    return out


@router.post("/lock")
def lock(body: LockIn) -> dict[str, Any]:
    run_dir = _run_dir(body.run_id)
    job = ask_job.read_json(run_dir / ask_job.ASK_DIR / ask_job.JOB) or {}
    draft = ask_job.read_json(run_dir / ask_job.ASK_DIR / ask_job.DRAFT)
    if job.get("kind") != "spec" or not isinstance(draft, dict):
        raise HTTPException(409, f"{body.run_id} has no draft Spec to lock (it was locked already, or its spec job "
                                 "did not finish)")
    asked = {a["point"] for a in draft.get("asks", [])}
    answers, constraints = _clean(body.answers, "answer"), _clean(body.constraints, "constraint")
    unknown = sorted(set(answers) - asked)
    if unknown:
        raise HTTPException(422, f"answers to points the Spec did not ask: {unknown}")
    if len(answers) > MAX_ANSWERS:
        raise HTTPException(422, f"at most {MAX_ANSWERS} answers are used by the Spec step; you gave {len(answers)}")
    with _lock:
        _busy()
        return _start(run_dir, {**job, "kind": "run", "answers": answers, "constraints": constraints})


def _steps(run_dir: Path, qid: str) -> list[dict[str, Any]]:
    """Per step: waiting, running, done (seconds, count), skipped, or problem, from events.jsonl."""
    out = {s: {"step": s, "state": "waiting"} for s in STEPS}
    problem = ""
    try:
        lines = (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("qid") != qid and not (e.get("step") == "run" and e.get("kind") == "problem"):
            continue
        d = e.get("data") or {}
        if e.get("step") in out:
            s = out[e["step"]]
            if e.get("kind") == "start":
                s.update(state="running", started=e.get("ts"))
            elif e.get("kind") == "end":
                s.update(state="done", seconds=d.get("seconds"), count=d.get("count"))
            elif e.get("kind") == "info" and d.get("skipped"):
                s.update(state="skipped")
        elif e.get("step") == "run" and e.get("kind") == "problem":
            problem = ask_job.scrub(str(d.get("error") or d.get("message") or "problem"))[:600]
    if problem:
        for s in out.values():
            if s["state"] == "running":
                s.update(state="problem", error=problem)
    return list(out.values())


def _score(run_dir: Path, qid: str, domain: str) -> dict[str, Any] | None:
    """The question's score once written: its part of eval.json (only questions with a frozen gold file are scored)."""
    if not scoring.has_gold(domain, qid):
        return None
    ev = ask_job.read_json(run_dir / "eval.json") or {}
    q = (ev.get("questions") or {}).get(qid)
    return {"kind": "gold", "question": q} if isinstance(q, dict) else None


@router.get("/job")
def status() -> dict[str, Any]:
    running()                       # also finds the last job after a server restart
    run_id = _job["run_id"]
    if not run_id:
        return {"state": "idle"}
    run_dir = RUNS_ROOT / run_id
    job = ask_job.read_json(run_dir / ask_job.ASK_DIR / ask_job.JOB) or {}
    st = ask_job.read_json(run_dir / ask_job.ASK_DIR / ask_job.STATUS) or {}
    state = st.get("state", "starting")
    if state in ("starting", "running") and not running():
        state = "cancelled" if st.get("cancelled") else "failed"
        st.setdefault("error", "the job ended without saying why")
    qid, domain = job.get("qid", ""), (job.get("config") or {}).get("domain", "")
    out: dict[str, Any] = {"state": state, "kind": job.get("kind"), "run_id": run_id, "qid": qid, "domain": domain,
                           "question": job.get("question"), "started": st.get("started"), "ended": st.get("ended"),
                           "error": st.get("error") if state in ("failed", "cancelled") else None,
                           "has_gold": scoring.has_gold(domain, qid) if domain else False}
    if job.get("kind") == "spec":
        draft = ask_job.read_json(run_dir / ask_job.ASK_DIR / ask_job.DRAFT)
        out["draft"] = draft if isinstance(draft, dict) else None
    else:
        out.update(answers=job.get("answers") or {}, constraints=job.get("constraints") or {},
                   steps=_steps(run_dir, qid), score_state=st.get("score"),
                   score=_score(run_dir, qid, domain) if state == "done" else None)
    return out


@router.post("/cancel")
def cancel() -> dict[str, Any]:
    with _lock:
        if not running():
            raise HTTPException(409, "no job is running")
        run_dir = RUNS_ROOT / _job["run_id"]
        st = ask_job.read_json(run_dir / ask_job.ASK_DIR / ask_job.STATUS) or {}
        proc = _job["proc"]
        pid = proc.pid if proc is not None else st.get("pid")
        try:
            os.killpg(os.getpgid(pid), signal.SIGTERM)
        except (OSError, TypeError):
            pass
        if proc is not None:
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(os.getpgid(pid), signal.SIGKILL)
                proc.wait(timeout=5)
        ask_job.set_status(run_dir, state="cancelled", cancelled=True, ended=time.time(), error="cancelled by you")
    return status()
