"""/api/evqa/ask: the Ask pane's jobs. The worker process is replaced by a fake; no model is called."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from evqa.contracts import Name, OpenPoint, Spec, Dimension
from webapp import ask_job, evqa_ask_api
from webapp.app import create_app
from webapp.settings import Settings

QID = "p01"
QUESTION = "What rank did team Alder Lab reach in the shared task?"


class FakeProc:
    def __init__(self) -> None:
        self.pid, self.done = 999_999, False

    def poll(self) -> int | None:
        return 0 if self.done else None

    def wait(self, timeout: float | None = None) -> int:
        self.done = True
        return 0


def spec_of(qid: str, fixed: dict[str, str] | None = None, points: dict[str, str] | None = None) -> Spec:
    return Spec(qid=qid, question="q", type="lookup", subjects=[Name(label="Pedim v. Detam Media")],
                measure=Name(label="costs awarded"),
                dimensions=[Dimension(key=k, question=f"Which {k}?", why="the user's constraint" if k == "court" else "w",
                                      fixed_value=v, quote=v) for k, v in (fixed or {}).items()],
                open_points=[OpenPoint(id=p, question="?", choice=c) for p, c in (points or {}).items()]).seal()


@pytest.fixture
def env(tmp_path: Path, monkeypatch) -> dict[str, Any]:
    from evqa import corpus, scoring
    qdir = tmp_path / "dataset" / "webis" / "questions"
    qdir.mkdir(parents=True)
    (qdir / "practice.jsonl").write_text(json.dumps({"qid": QID, "split": "practice", "type": "lookup", "question": QUESTION,
                                                     "intent_card": [{"point": "other_names", "label": "other names",
                                                                      "answer": "none"}]}) + "\n")
    monkeypatch.setattr(evqa_ask_api, "DATASET", tmp_path / "dataset")
    monkeypatch.setattr(corpus, "DATASET", tmp_path / "dataset")
    monkeypatch.setattr(scoring, "gold", lambda d: {QID: {"qid": QID}} if d == "webis" else {})
    monkeypatch.setattr(evqa_ask_api, "RUNS_ROOT", tmp_path / "runs")
    monkeypatch.setattr(evqa_ask_api, "_job", {"proc": None, "run_id": ""})
    procs: list[FakeProc] = []

    def launch(run_dir: Path) -> FakeProc:      # what the worker would leave behind, minus the model calls
        job = ask_job.read_json(run_dir / "ask" / "job.json")
        ask_job.set_status(run_dir, state="running", kind=job["kind"], started=time.time())
        if job["kind"] == "spec":
            ask_job.write_json(run_dir / "ask" / "draft.json", {"spec": spec_of(job["qid"]).model_dump(mode="json"),
                               "asks": [{"point": "other_names", "ask": "Other names?"},
                                        {"point": "time_point", "ask": "Which time?"},
                                        {"point": "dose", "ask": "Which dose?"},
                                        {"point": "patient_group", "ask": "Which group?"}]})
        procs.append(FakeProc())
        return procs[-1]

    monkeypatch.setattr(evqa_ask_api, "launch", launch)
    app = FastAPI()
    app.include_router(evqa_ask_api.router, prefix="/api")
    return {"c": TestClient(app), "procs": procs, "root": tmp_path / "runs"}


def finish(env: dict[str, Any], state: str = "done") -> None:
    env["procs"][-1].done = True
    ask_job.set_status(env["root"] / evqa_ask_api._job["run_id"], state=state, ended=time.time())


def test_questions_show_the_pipeline_view_only(env) -> None:
    qs = env["c"].get("/api/evqa/ask/questions/webis").json()
    q = next(x for x in qs if x["qid"] == QID)
    assert set(q) == {"qid", "question", "intent_card", "split", "has_gold"} and q["has_gold"] is True
    assert all(set(c) <= {"point", "answer"} for c in q["intent_card"])          # no gold, type or answerable
    assert env["c"].get("/api/evqa/ask/questions/nope").status_code == 404
    assert env["c"].get("/api/evqa/ask/questions/..").status_code == 404


def test_spec_job_writes_a_presentation_run_and_blocks_a_second_job(env) -> None:
    c = env["c"]
    assert c.get("/api/evqa/ask/job").json() == {"state": "idle"}
    r = c.post("/api/evqa/ask/spec", json={"domain": "webis", "qid": QID})
    assert r.status_code == 200, r.text
    run_id = r.json()["run_id"]
    assert run_id.startswith("ask-webis-") and r.json()["kind"] == "spec"
    cfg = json.loads(json.dumps(__import__("yaml").safe_load((env["root"] / run_id / "config.yaml").read_text())))
    assert cfg["mode"] == "presentation" and cfg["questions"] == [QID] and cfg["llm"]["model"] == "claude-haiku-5-5"
    job = ask_job.read_json(env["root"] / run_id / "ask" / "job.json")
    assert job["question"] == QUESTION                                           # text from the dataset
    busy = c.post("/api/evqa/ask/spec", json={"domain": "webis", "question": "anything"})
    assert busy.status_code == 409 and "already running" in busy.json()["detail"]
    finish(env)
    got = c.get("/api/evqa/ask/job").json()
    assert got["state"] == "done" and got["has_gold"] and len(got["draft"]["asks"]) == 4


def test_typed_question_has_no_gold_and_bad_input_is_refused(env) -> None:
    c = env["c"]
    assert c.post("/api/evqa/ask/spec", json={"domain": "webis", "question": "  "}).status_code == 422
    assert c.post("/api/evqa/ask/spec", json={"domain": "webis", "qid": "Q-none"}).status_code == 404
    assert c.post("/api/evqa/ask/spec", json={"domain": "no_such", "question": "x"}).status_code == 404
    r = c.post("/api/evqa/ask/spec", json={"domain": "webis", "question": "How   long are hearings?"}).json()
    assert r["qid"].startswith("ASK-") and r["question"] == "How long are hearings?" and r["has_gold"] is False


def test_lock_checks_answers_then_starts_the_run(env) -> None:
    c = env["c"]
    run_id = c.post("/api/evqa/ask/spec", json={"domain": "webis", "qid": QID}).json()["run_id"]
    early = c.post("/api/evqa/ask/lock", json={"run_id": run_id})
    assert early.status_code == 409                                               # spec job still running
    finish(env)
    lock = lambda **kw: c.post("/api/evqa/ask/lock", json={"run_id": run_id, **kw})   # noqa: E731
    assert lock(answers={"colour": "red"}).status_code == 422                     # not asked
    four = {"other_names": "a", "time_point": "b", "dose": "c", "patient_group": "d"}
    assert lock(answers=four).status_code == 422                                  # more than spec.run uses
    assert lock(constraints={"bad key!": "x"}).status_code == 422
    assert c.post("/api/evqa/ask/lock", json={"run_id": "../x"}).status_code == 404
    r = lock(answers={"time_point": " 24  weeks ", "dose": ""}, constraints={"court": "appeal"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["kind"] == "run" and body["answers"] == {"time_point": "24 weeks"}
    assert body["constraints"] == {"court": "appeal"} and [s["state"] for s in body["steps"]] == ["waiting"] * 5
    finish(env)
    assert lock().status_code == 409                                              # locked already


def test_steps_come_from_events_and_problems_are_scrubbed(env) -> None:
    c = env["c"]
    run_id = c.post("/api/evqa/ask/spec", json={"domain": "webis", "qid": QID}).json()["run_id"]
    finish(env)
    c.post("/api/evqa/ask/lock", json={"run_id": run_id})
    events = env["root"] / run_id / "events.jsonl"
    lines = [{"step": "spec", "kind": "start"}, {"step": "spec", "kind": "end", "data": {"seconds": 1.5, "count": 1}},
             {"step": "find", "kind": "start"}, {"step": "find", "kind": "start", "qid": "other"},
             {"step": "run", "kind": "problem", "data": {"error": "LLMError: api_key=sk-abcdefghijkl failed"}}]
    events.write_text("".join(json.dumps({"ts": 1, "qid": QID, **e}) + "\n" for e in lines))
    steps = {s["step"]: s for s in c.get("/api/evqa/ask/job").json()["steps"]}
    assert steps["spec"]["state"] == "done" and steps["spec"]["seconds"] == 1.5
    assert steps["find"]["state"] == "problem" and "sk-abc" not in steps["find"]["error"]
    assert steps["extract"]["state"] == "waiting"


def test_cancel_stops_the_job(env) -> None:
    c = env["c"]
    assert c.post("/api/evqa/ask/cancel").status_code == 409
    c.post("/api/evqa/ask/spec", json={"domain": "webis", "qid": QID})
    r = c.post("/api/evqa/ask/cancel").json()
    assert r["state"] == "cancelled" and r["error"] == "cancelled by you"
    assert c.post("/api/evqa/ask/spec", json={"domain": "webis", "qid": QID}).status_code == 200


def test_score_is_the_questions_part_of_eval_json(env) -> None:
    c = env["c"]
    run_id = c.post("/api/evqa/ask/spec", json={"domain": "webis", "qid": QID}).json()["run_id"]
    finish(env)
    c.post("/api/evqa/ask/lock", json={"run_id": run_id})
    finish(env)
    assert c.get("/api/evqa/ask/job").json()["score"] is None                     # no eval.json yet
    (env["root"] / run_id / "eval.json").write_text(json.dumps({"questions": {QID: {"qid": QID, "l3": 1.0}}}))
    assert c.get("/api/evqa/ask/job").json()["score"] == {"kind": "gold", "question": {"qid": QID, "l3": 1.0}}


def test_writes_only_from_loopback(env, tmp_path: Path) -> None:
    settings = Settings(WEBAPP_DIST=str(tmp_path / "none"), WEBAPP_WRITE_CLIENTS="127.0.0.1")  # type: ignore[call-arg]
    r = TestClient(create_app(settings)).post("/api/evqa/ask/spec", json={"domain": "webis", "qid": QID})
    assert r.status_code == 403 and "writes and jobs" in r.json()["detail"]
    assert env["procs"] == []                                                      # no job started


# ---------------------------------------------------------------- the worker, with spec.run faked
def test_worker_records_asks_and_locks_with_answers_and_constraints(tmp_path: Path, monkeypatch) -> None:
    from evqa import spec as evqa_spec
    seen: list[dict[str, str | None]] = []

    def fake_run(q, cfg, ask_user):
        got = {p: ask_user(p, f"ask {p}") for p in ("other_names", "time_point")}
        seen.append(got)
        return spec_of(q["qid"], fixed={"dose": "20 mg"}, points={p: v or "all" for p, v in got.items()})

    monkeypatch.setattr(evqa_spec, "run", fake_run)
    job = {"kind": "spec", "qid": "ASK-1", "question": "q?",
           "config": {"name": "ask-x", "domain": "webis", "mode": "presentation", "questions": ["ASK-1"]}}
    ask_job.do_spec(tmp_path, job)
    draft = ask_job.read_json(tmp_path / "ask" / "draft.json")
    assert [a["point"] for a in draft["asks"]] == ["other_names", "time_point"] and seen[-1] == {
        "other_names": None, "time_point": None}
    s = ask_job.locked_spec({**job, "answers": {"time_point": "24 weeks", "other_names": " "},
                             "constraints": {"dose": "5 mg", "court": "appeal"}})
    assert seen[-1] == {"other_names": None, "time_point": "24 weeks"}
    fixed = {d.key: d.fixed_value for d in s.fixed_dims()}
    assert fixed == {"dose": "20 mg", "court": "appeal"}                         # the question's column wins
    assert s.sha256 == spec_of("ASK-1", fixed=fixed, points={"other_names": "all", "time_point": "24 weeks"}).sha256


def test_worker_scrubs_secrets_and_skips_scoring_without_gold(tmp_path: Path) -> None:
    assert ask_job.scrub("Bearer abcdefghijkl and token: xyz123 and sk-ant-0123456789") == \
        "[hidden] and [hidden] and [hidden]"
    job = {"qid": "ASK-1", "config": {"domain": "webis"}}
    assert ask_job.score(tmp_path, job) == {"state": "no gold"}
