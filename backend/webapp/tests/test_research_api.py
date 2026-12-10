"""/api/research/ask: live research-agent questions. The papers are one small paper and the model is scripted
(Meter's `ask`); no model is called."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from evqa.compiler.calls import Meter
from evqa.research.index import Index
from evqa.research.structure import read_paper
from evqa.tests.test_research import PAPER
from webapp import research_api
from webapp.app import create_app
from webapp.settings import Settings

QUESTION = 'Which variety has the highest yield in "Barley on Sandy Soil"?'
ANSWER = [{"note": "", "calls": [{"tool": "read", "id": "P1/T1"}]},
          {"note": "", "calls": [{"tool": "compute", "op": "extreme", "direction": "max", "scope": {"papers": ["P1"]},
                                  "select": [{"table": "P1/T1", "column": "c2", "rows": "all"}]},
                                 {"tool": "answer", "use": "k1"}]}]
KEYS = {"qid", "question", "mode", "version", "status", "qualified", "sentence", "values", "names", "evidence", "result",
        "turns", "trace", "seen", "searches", "computes", "cost", "seconds",
        "start_context"}   # runs/research/dev2/run1/N/d01.json; start_context: the source text the agent starts with


@pytest.fixture
def client(tmp_path: Path, monkeypatch) -> TestClient:
    docs = {"P1": read_paper("P1", PAPER)}
    monkeypatch.setattr(research_api, "LIVE", tmp_path / "live")
    monkeypatch.setattr(research_api, "_corpus", {"docs": docs, "index": Index(docs)})
    monkeypatch.setattr(research_api, "_jobs", research_api.OrderedDict())
    return TestClient(create_app(Settings(WEBAPP_DIST=str(tmp_path / "none"))))  # type: ignore[call-arg]


def script(monkeypatch, replies: list[dict]) -> None:
    def meter(qid: str) -> Meter:
        it = iter(replies)
        return Meter(f"research/{qid}", ask=lambda step, prompt: json.dumps(next(it)))
    monkeypatch.setattr(research_api, "make_meter", meter)


def wait(c: TestClient, job_id: str) -> dict[str, Any]:
    for _ in range(200):
        r = c.get(f"/api/research/ask/{job_id}")
        assert r.status_code == 200
        if r.json()["status"] in ("done", "error"):
            return r.json()
        time.sleep(0.05)
    raise AssertionError("the job did not finish")


def test_ask_then_poll_to_done(client: TestClient, monkeypatch, tmp_path: Path) -> None:
    script(monkeypatch, ANSWER)
    r = client.post("/api/research/ask", json={"question": QUESTION})
    assert r.status_code == 200
    job_id = r.json()["id"]
    out = wait(client, job_id)
    assert out["status"] == "done" and out["question"] == QUESTION and isinstance(out["seconds"], float)
    assert set(out["result"]) == KEYS and out["result"]["names"] == ["BG"] and out["result"]["mode"] == "execute"
    assert json.loads((tmp_path / "live" / f"{job_id}.json").read_text()) == out
    research_api._jobs.clear()                                   # gone from memory: read back from the file
    assert client.get(f"/api/research/ask/{job_id}").json() == out


def test_empty_or_long_question_is_422(client: TestClient) -> None:
    assert client.post("/api/research/ask", json={"question": "   "}).status_code == 422
    assert client.post("/api/research/ask", json={"question": "x" * 1001}).status_code == 422
    assert client.post("/api/research/ask", json={}).status_code == 422


def test_unknown_id_is_404(client: TestClient) -> None:
    assert client.get("/api/research/ask/20261209-120000-abcdef").status_code == 404
    assert client.get("/api/research/ask/..%2Fsecret").status_code == 404


def test_agent_exception_becomes_error(client: TestClient, monkeypatch) -> None:
    def broken(qid: str) -> Meter:
        def ask(step: str, prompt: str) -> str:
            raise RuntimeError("model went away")
        return Meter(qid, ask=ask)
    monkeypatch.setattr(research_api, "make_meter", broken)
    out = wait(client, client.post("/api/research/ask", json={"question": QUESTION}).json()["id"])
    assert out["status"] == "error" and out["error"] == "RuntimeError: model went away" and "result" not in out
    assert "Traceback" not in json.dumps(out)


def test_corpus_says_how_many_papers_are_on_disk(client: TestClient, tmp_path: Path, monkeypatch) -> None:
    assert client.get("/api/research/corpus").json() == {"corpus": "webis100", "papers": 1}      # the loaded papers
    monkeypatch.setattr(research_api, "_corpus", {})
    monkeypatch.setattr(research_api.paths, "DATASET", tmp_path / "dataset")
    assert client.get("/api/research/corpus").json() == {"corpus": "webis100", "papers": 0}      # the corpus folder is gone
    (tmp_path / "dataset" / "webis100" / "P1").mkdir(parents=True)
    (tmp_path / "dataset" / "webis100" / "P1" / "paper.md").write_text("# x\n", encoding="utf-8")
    assert client.get("/api/research/corpus").json()["papers"] == 1
