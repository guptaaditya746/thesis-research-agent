"""/api/generate: the generator's command line, one job at a time, cancel, and the progress read from a run's files
as they appear. The subprocess is replaced: no generator and no model runs here."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from webapp import generate_api, jobs, kgbench_api

IDEA = "--why do long texts hurt one model?  (any style)"


def put(file: Path, data: Any) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def call(tokens_in: int, tokens_out: int) -> str:
    return json.dumps({"key": "k", "reply": "x" * 50, "usage": {"input_tokens": tokens_in, "cache_read_input_tokens": 10,
                                                               "output_tokens": tokens_out, "cost_usd": 0.01}}) + "\n"


class FakeJobs:
    """Stands in for webapp.jobs: records what would be started and lets the test end or kill the "process"."""

    def __init__(self) -> None:
        self.started: list[dict[str, Any]] = []
        self.live: set[int] = set()
        self.stopped: list[int] = []

    def start(self, cmd: list[str], cwd: Path, log: Path, env: dict[str, str] | None = None) -> int:
        pid = 4000 + len(self.started)
        self.started.append({"cmd": cmd, "cwd": cwd, "log": log})
        self.live.add(pid)
        return pid

    def alive(self, pid: int | None, marker: str) -> bool:
        return pid in self.live

    def stop(self, pid: int | None, marker: str) -> bool:
        self.stopped.append(pid or 0)
        self.live.discard(pid or 0)
        return True


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeJobs:
    f = FakeJobs()
    for name in ("start", "alive", "stop"):
        monkeypatch.setattr(jobs, name, getattr(f, name))
    monkeypatch.setattr(generate_api, "RUNS", tmp_path / "kgbench")
    monkeypatch.setattr(generate_api, "_usage", {})
    monkeypatch.setattr(kgbench_api, "_cache", {})
    (tmp_path / "kgbench").mkdir()
    return f


@pytest.fixture
def client(fake: FakeJobs) -> TestClient:
    app = FastAPI()
    app.include_router(generate_api.router, prefix="/api")
    return TestClient(app)


def states(view: dict[str, Any]) -> list[str]:
    return [s["state"] for s in view["stages"]]


def test_start_builds_the_command_and_one_job_at_a_time(client: TestClient, fake: FakeJobs, tmp_path: Path) -> None:
    first = client.get("/api/generate").json()
    assert first["busy"] is None and first["defaults"] == {"papers": 3, "total_budget": 3_000_000} and first["jobs"] == []
    r = client.post("/api/generate", json={"idea": IDEA})
    assert r.status_code == 200
    run_id = r.json()["id"]
    assert run_id.startswith("ui_") and len(fake.started) == 1
    job = fake.started[0]
    assert job["cwd"] == generate_api.FACTORY and job["log"] == tmp_path / "kgbench" / f"{run_id}.log"
    assert job["cmd"] == ["uv", "run", "--no-sync", "python", "-m", "paperfactory.kgbench.generate", f"--idea={IDEA}",
                          "--papers", "3", "--total-budget", "3000000", "--out", str(tmp_path / "kgbench" / run_id)]
    saved = json.loads((tmp_path / "kgbench" / f"{run_id}.job.json").read_text())
    assert saved["pid"] == 4000 and saved["idea"] == IDEA and saved["state"] == "running"

    assert client.get("/api/generate").json()["busy"] == run_id
    busy = client.post("/api/generate", json={"idea": "another idea"})
    assert busy.status_code == 409 and run_id in busy.json()["detail"] and len(fake.started) == 1

    view = client.get(f"/api/generate/{run_id}").json()                       # nothing written yet
    assert (view["state"], view["idea"], view["papers"], view["can_cancel"]) == ("running", IDEA, 3, True)
    assert states(view) == ["running", "waiting", "waiting", "waiting", "waiting"]
    assert view["tokens"] == {"used": 0, "calls": 0, "cost_usd": 0.0, "budget": 3_000_000}


def test_options_are_checked(client: TestClient, fake: FakeJobs) -> None:
    for bad in ({"idea": "  "}, {"idea": "x", "papers": 1}, {"idea": "x", "papers": 9}, {"idea": "x", "total_budget": 5},
                {"idea": "x", "out": "/tmp/elsewhere"}, {}):
        assert client.post("/api/generate", json=bad).status_code == 422, bad
    assert fake.started == []
    ok = client.post("/api/generate", json={"idea": "x", "papers": 4, "total_budget": 500_000})
    assert ok.status_code == 200 and fake.started[0]["cmd"][7:11] == ["--papers", "4", "--total-budget", "500000"]


def test_progress_follows_the_files(client: TestClient, fake: FakeJobs, tmp_path: Path) -> None:
    run_id = client.post("/api/generate", json={"idea": IDEA}).json()["id"]
    root = tmp_path / "kgbench" / run_id
    priv = root / "private"
    put(priv / "idea.json", {"text": IDEA, "options": {}})
    put(priv / "world_draft.json", {})
    put(priv / "calls.jsonl", call(1000, 500))
    view = client.get(f"/api/generate/{run_id}").json()
    assert states(view)[0] == "running" and "first draft" in view["stages"][0]["preview"]["note"]
    assert view["tokens"]["used"] == 1510 and view["tokens"]["calls"] == 1

    put(priv / "stages/world.json", {"key": "k", "value": {
        "papers": [{"id": "PaperA", "title": "Long Texts", "year": 2020, "role": "first study"}, {"id": "PaperB", "title": "A Rerun", "year": 2022}],
        "propositions": [1, 2, 3], "designs": [1], "measurements": [1, 2], "links": [1]}})
    with (priv / "calls.jsonl").open("a") as f:
        f.write(call(2000, 1000) + '{"key": "half written')              # the last line is not whole yet
    view = client.get(f"/api/generate/{run_id}").json()
    assert states(view) == ["done", "running", "waiting", "waiting", "waiting"]
    assert view["stages"][0]["preview"]["papers"][0] == {"id": "PaperA", "title": "Long Texts", "year": 2020, "role": "first study"}
    assert view["stages"][0]["preview"]["propositions"] == 3
    assert view["tokens"]["used"] == 1510 + 3010 and view["tokens"]["calls"] == 2

    put(priv / "stages/briefs.json", {"key": "k", "value": {}})
    put(priv / "stages/papers.json", {"key": "k", "value": {"PaperA": "# Long Texts\n\none two three\n", "PaperB": "# A Rerun\n\nfour\n"}})
    put(priv / "stages/integrity.json", {"key": "k", "value": {"papers": {}, "report": {"PaperA": {"issues": [1, 2], "remaining": []}}}})
    put(priv / "stages/qf_candidates.json", {"key": "k", "value": [{"id": "Q01"}, {"id": "Q02"}, {"id": "Q03"}]})
    view = client.get(f"/api/generate/{run_id}").json()
    assert states(view) == ["done", "done", "done", "running", "waiting"]
    assert view["stages"][1]["preview"]["papers"] == [{"id": "PaperA", "title": "Long Texts", "words": 6}, {"id": "PaperB", "title": "A Rerun", "words": 4}]
    assert view["stages"][2]["preview"]["papers"] == [{"id": "PaperA", "issues": 2, "left": 0}]
    assert view["stages"][3]["preview"] == {"candidates": 3} and view["collection"] is None

    put(priv / "stages/qf_gold.json", {"key": "k", "value": {"gold": [{}, {}]}})
    put(priv / "stages/validated.json", {"key": "k", "value": {"report": {"counts": {"kept": 2, "rejected": 1, "needs_review": 0}}}})
    view = client.get(f"/api/generate/{run_id}").json()                       # outputs and audit are still being written
    assert states(view) == ["done", "done", "done", "done", "running"] and view["state"] == "running"

    put(root / "public/questions.json", [{"id": "Q01", "question": "?"}, {"id": "Q02", "question": "?"}])
    put(priv / "manifest.json", {"status": "ok", "seconds": 1291.6, "integrity": "pass", "settings": {"n_papers": 3, "total_budget": 3_000_000},
                                 "seconds_by_stage": {"world": 315.1, "briefs": 0.0, "papers": 196.1, "integrity": 181.2,
                                                      "qf_candidates": 41.3, "qf_gold": 388.6, "validated": 162.1}})
    fake.live.clear()                                                          # the process ended
    view = client.get(f"/api/generate/{run_id}").json()
    assert (view["state"], view["status"], view["collection"], view["seconds"], view["audit"]) == ("done", "ok", run_id, 1291.6, "pass")
    assert states(view) == ["done"] * 5 and [s["seconds"] for s in view["stages"]] == [315.1, 196.1, 181.2, 429.9, 162.1]
    assert view["stages"][4]["preview"] == {"kept": 2, "rejected": 1, "needs_review": 0, "released": 2}
    assert view["can_cancel"] is False and client.get("/api/generate").json()["busy"] is None


def test_failed_and_cancelled_and_stopped_runs(client: TestClient, fake: FakeJobs, tmp_path: Path) -> None:
    run_id = client.post("/api/generate", json={"idea": IDEA}).json()["id"]
    priv = tmp_path / "kgbench" / run_id / "private"
    put(priv / "stages/world.json", {"key": "k", "value": {"papers": []}})
    put(tmp_path / "kgbench" / f"{run_id}.log", "Traceback\nStageError: integrity token=abc123secret\n")
    cancelled = client.post(f"/api/generate/{run_id}/cancel")
    assert cancelled.status_code == 200 and fake.stopped == [4000]
    view = cancelled.json()
    assert view["state"] == "cancelled" and states(view) == ["done", "waiting", "waiting", "waiting", "waiting"]
    assert view["log"][-1] == "StageError: integrity [hidden]"                # nothing that looks like a secret
    assert client.post(f"/api/generate/{run_id}/cancel").status_code == 409  # not running any more

    put(priv / "manifest.json", {"status": "failed", "failed_stage": "papers", "error": "StageError: papers: budget exceeded"})
    view = client.get(f"/api/generate/{run_id}").json()
    assert view["state"] == "failed" and states(view)[:2] == ["done", "failed"] and "budget exceeded" in view["error"]


def test_a_run_made_by_hand_and_unknown_ids(client: TestClient, tmp_path: Path) -> None:
    priv = tmp_path / "kgbench" / "heldout_H05" / "private"                   # no job record: started in a shell
    put(priv / "idea.json", {"text": "by hand"})
    put(priv / "stages/world.json", {"key": "k", "value": {"papers": []}})
    put(tmp_path / "kgbench" / "heldout_H05.start", "1796856765\n")
    view = client.get("/api/generate/heldout_H05").json()
    assert (view["state"], view["started"], view["started_here"], view["can_cancel"]) == ("running", 1796856765, False, False)
    assert states(view)[:2] == ["done", "running"]                            # its files changed a moment ago
    assert client.post("/api/generate/heldout_H05/cancel").status_code == 409
    for bad in ("nope", "..", "%2E%2E", "heldout_H05%2Fprivate"):
        assert client.get(f"/api/generate/{bad}").status_code == 404, bad
