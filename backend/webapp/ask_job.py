"""One Ask job of the Workbench (webapp/evqa_ask_api.py), run in its own process so Cancel can stop it.

    python -m webapp.ask_job <run_dir>      # reads <run_dir>/ask/job.json, writes <run_dir>/ask/status.json

Two kinds, both through the code `evqa run` uses; no prompt or pipeline logic lives here:
- "spec": spec.run(question, cfg) in presentation mode with an ask_user that answers nothing and records each point
  it would ask -> ask/draft.json {spec, asks: [{point, ask}]}. Every open point then holds its default.
- "run": spec.run again, now answering from the user's answers (spec.run takes at most spec.build.MAX_QUESTIONS of
  them, in its own order); the user's own constraints are added as fixed columns and the spec is sealed again; it is
  written as <qid>/spec.json, so run.run_question skips its Spec step and runs Find -> Extract -> Link -> Answer,
  logging to events.jsonl like any run. Then, when the question has a frozen gold file (evqa/scoring.py), the run is
  scored as `evqa eval` does (scoring.score_run). Webis questions are scored with thesis-scorer, not here.

The status file holds a state (running, done, failed), the kind, timestamps and, on failure, an error line with
anything that looks like a key or token replaced; the job's stderr goes to ask/worker.log, which no endpoint serves.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import traceback
from pathlib import Path
from typing import Any

ASK_DIR = "ask"
JOB, STATUS, DRAFT, LOG = "job.json", "status.json", "draft.json", "worker.log"
_SECRET = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|(?i:bearer)\s+[A-Za-z0-9._\-]{8,}|"
                     r"(?i:(?:api[_-]?key|token|secret|password)\s*[=:]\s*)\S+)")


def scrub(text: str) -> str:
    """The text with anything that looks like a key, token or password replaced by [hidden]."""
    return _SECRET.sub("[hidden]", text)


def write_json(path: Path, data: Any) -> None:
    """Write via a temp file and rename, so a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def set_status(run_dir: Path, **fields: Any) -> None:
    path = run_dir / ASK_DIR / STATUS
    write_json(path, {**(read_json(path) or {}), **fields})


def question_record(job: dict[str, Any]) -> dict[str, Any]:
    """What the pipeline sees (corpus.pipeline_record shape): qid, question; the intent card stays empty, as the
    user's answers come from the screen (presentation mode)."""
    return {"qid": job["qid"], "question": job["question"], "intent_card": []}


def config(job: dict[str, Any]):
    from evqa.contracts import RunConfig
    return RunConfig.model_validate(job["config"])


def do_spec(run_dir: Path, job: dict[str, Any]) -> None:
    from evqa import spec
    asks: list[dict[str, str]] = []

    def record(point: str, ask: str) -> None:
        asks.append({"point": point, "ask": ask})
        return None

    s = spec.run(question_record(job), config(job), record)
    write_json(run_dir / ASK_DIR / DRAFT, {"spec": s.model_dump(mode="json"), "asks": asks})


def locked_spec(job: dict[str, Any]):
    """spec.run with the user's answers, then the user's constraints as fixed columns (a constraint never replaces a
    column the question fixed), sealed again."""
    from evqa import spec
    from evqa.contracts import Dimension
    answers = {k: v for k, v in (job.get("answers") or {}).items() if str(v).strip()}
    s = spec.run(question_record(job), config(job), lambda point, _ask: answers.get(point))
    fixed = {d.key for d in s.fixed_dims()}
    extra = {k: str(v) for k, v in (job.get("constraints") or {}).items() if k not in fixed and str(v).strip()}
    if extra:
        s.dimensions = [d for d in s.dimensions if d.key not in extra] + [
            Dimension(key=k, question=f"Which {k.replace('_', ' ')}?", why="the user's constraint", fixed_value=v,
                      quote=v) for k, v in extra.items()]
        s.columns = [c for c in s.columns if c not in extra]
    return s.seal()


def do_run(run_dir: Path, job: dict[str, Any]) -> None:
    from evqa import run as evqa_run
    cfg, qid = config(job), job["qid"]
    events = evqa_run.Events(run_dir / "events.jsonl")
    evqa_run.check_manifest(run_dir, events, cfg)
    events.log("run", "start", run_id=run_dir.name, questions=[qid], source="workbench ask")
    t0 = time.monotonic()
    events.log("spec", "start", qid)
    s = locked_spec(job)
    evqa_run._dump(run_dir / qid / "spec.json", s)
    events.log("spec", "end", qid, seconds=round(time.monotonic() - t0, 3), count=1,
               answers=sorted(job.get("answers") or {}), constraints=sorted(job.get("constraints") or {}))
    ok = evqa_run.run_question(question_record(job), cfg, run_dir / qid, events)
    events.log("run", "end", seconds=round(time.monotonic() - t0, 3), questions=1, answered=int(ok),
               failed=[] if ok else [qid])
    if not ok:
        raise RuntimeError("the run stopped with a problem; see the steps")
    set_status(run_dir, score=score(run_dir, job))


def score(run_dir: Path, job: dict[str, Any]) -> dict[str, Any]:
    """{state: scored | no gold}: what `evqa eval` would write for this one question."""
    from evqa import scoring
    domain, qid = job["config"]["domain"], job["qid"]
    if not scoring.has_gold(domain, qid):
        return {"state": "no gold"}
    scoring.score_run(run_dir, domain)
    return {"state": "scored"}


def main(argv: list[str] | None = None) -> int:
    run_dir = Path((argv or sys.argv[1:])[0]).resolve()
    job = read_json(run_dir / ASK_DIR / JOB)
    if not isinstance(job, dict):
        print(f"no {ASK_DIR}/{JOB} in {run_dir}", file=sys.stderr)
        return 2
    set_status(run_dir, state="running", kind=job["kind"], pid=os.getpid(), started=time.time())
    try:
        (do_spec if job["kind"] == "spec" else do_run)(run_dir, job)
    except Exception as e:   # noqa: BLE001 - the screen shows the error line
        traceback.print_exc()
        set_status(run_dir, state="failed", ended=time.time(), error=scrub(f"{type(e).__name__}: {e}")[:600])
        return 1
    set_status(run_dir, state="done", ended=time.time())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
