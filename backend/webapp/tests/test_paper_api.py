"""/api/paper/write: one made-up paper written live. The writer is the grower's fake writer (`--fake`); the Claude CLI
is replaced by a function that fails, so no model is called."""
from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from webapp import paper_api
from webapp.app import create_app
from webapp.settings import Settings

STAGES = ("world", "writing", "checking", "verifying", "done")


def no_model(*_a, **_k):
    raise AssertionError("a test must not call the model")


@pytest.fixture
def client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setattr(paper_api, "LIVE", tmp_path / "runs" / "story-live" / "papers")
    monkeypatch.setattr(paper_api, "FAKE", True)
    monkeypatch.setattr(paper_api.cli, "claude", no_model)
    monkeypatch.setattr(paper_api, "_jobs", paper_api.OrderedDict())
    return TestClient(create_app(Settings(WEBAPP_DIST=str(tmp_path / "none"))))  # type: ignore[call-arg]


def wait(client: TestClient, job_id: str) -> dict:
    for _ in range(600):
        out = client.get(f"/api/paper/write/{job_id}").json()
        if out["status"] in ("done", "error"):
            return out
        time.sleep(0.05)
    raise AssertionError("the job did not finish")


def test_a_job_writes_one_paper_with_events_and_only_into_its_folder(client: TestClient, tmp_path: Path) -> None:
    job_id = client.post("/api/paper/write", json={"seed": 7}).json()["id"]
    out = wait(client, job_id)
    assert out["status"] == "done" and out["stage"] == "done" and out["seconds"] >= 0
    ev = out["events"]
    assert ev and [e["t"] for e in ev] == sorted(e["t"] for e in ev)
    assert all(e["stage"] in STAGES and e["text"] for e in ev)
    assert ev[0]["text"].startswith("code made a world: 1 research line, 5 papers")
    assert {"world", "writing", "checking", "done"} <= {e["stage"] for e in ev}
    r = out["result"]
    assert set(r) == {"id", "title", "grown", "type", "line", "year", "venue", "authors", "text", "facts", "tables",
                      "figures", "writer_log"}                # papers/<P>.json of frontend/public/story/SCHEMA.md
    assert r["id"] == "P22" and r["grown"] and r["type"] == "method" and r["tables"] and r["writer_log"]["steps"] == []   # fake: no model step
    assert ev[0]["data"]["seed"] == 7 and ev[0]["data"]["line"]["papers"]["method1"] == "P22"
    for f in r["facts"]:                                   # every printed number stands at its span (all text is BMP)
        assert all(r["text"][a:b] == f["shown"] for a, b in f["spans"])
    folder = paper_api.LIVE / job_id
    written = {p for p in tmp_path.rglob("*") if p.is_file()}
    assert written and all(folder in p.parents for p in written)
    assert {p.name for p in written} == {"paper.md", "world.json", "facts.jsonl", "report.json", "job.json"}


def test_the_same_seed_makes_the_same_paper(client: TestClient) -> None:
    a = wait(client, client.post("/api/paper/write", json={"seed": 3}).json()["id"])["result"]
    b = wait(client, client.post("/api/paper/write", json={"seed": 3}).json()["id"])["result"]
    assert a["text"] == b["text"]


def test_a_second_job_while_one_runs_is_409(client: TestClient, monkeypatch) -> None:
    go = threading.Event()
    build = paper_api.make_world
    monkeypatch.setattr(paper_api, "make_world", lambda seed: go.wait(10) and build(seed))
    first = client.post("/api/paper/write", json={}).json()["id"]
    second = client.post("/api/paper/write", json={})
    assert second.status_code == 409 and first in second.json()["detail"]
    go.set()
    assert wait(client, first)["status"] == "done"
    assert client.post("/api/paper/write", json={}).status_code == 200


def test_an_error_is_one_short_line(client: TestClient, monkeypatch) -> None:
    def boom(seed: int):
        raise ValueError("no world today")
    monkeypatch.setattr(paper_api, "make_world", boom)
    out = wait(client, client.post("/api/paper/write", json={"seed": 1}).json()["id"])
    assert out["status"] == "error" and out["error"] == "ValueError: no world today" and "result" not in out


def test_unknown_job_and_bad_seed(client: TestClient) -> None:
    assert client.get("/api/paper/write/nope").status_code == 404
    assert client.post("/api/paper/write", json={"seed": -1}).status_code == 422
