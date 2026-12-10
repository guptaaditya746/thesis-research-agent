"""/api/library: corpora, papers with their facts, question sets with gold, scores. All from a made-up data folder."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from evqa import paths
from webapp import library_api

TEXT = "# Quillrank\n\nQuillrank reaches 0.512 on Ved-Legal.\n"
AT = TEXT.index("0.512")


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    dataset, seed, runs = tmp_path / "dataset", tmp_path / "seed" / "webis100", tmp_path / "runs"
    for pid, text in (("P1", "# Old paper\n\nRank 5.\n"), ("P21", TEXT)):
        (dataset / "webis100" / pid).mkdir(parents=True)
        (dataset / "webis100" / pid / "paper.md").write_text(text, encoding="utf-8")
    (dataset / "other" / "P1").mkdir(parents=True)                   # not a corpus of the UI
    (dataset / "other" / "P1" / "paper.md").write_text("# x\n", encoding="utf-8")
    (seed / "questions").mkdir(parents=True)
    fact = {"id": "F1", "paper": "P21", "kind": "result", "about": "Quillrank", "measure": "nDCG@10", "on": "Ved-Legal",
            "setting": {"params": "default"}, "value": "0.512", "shown": "0.512", "spans": [[AT, AT + 5]],
            "where": {"table": "P21/T1", "row": 0, "col": 1}}
    (seed / "facts.jsonl").write_text(json.dumps(fact) + "\n", encoding="utf-8")
    (seed / "facts-first20.jsonl").write_text(json.dumps(
        {"id": "N1", "paper": "P1", "kind": "count", "of": "run1", "field": "rank", "value": 5,
         "spans": [{"paper": "P1", "start": 14, "end": 20}, {"paper": "P2", "start": 1, "end": 2}]}) + "\n", encoding="utf-8")
    (seed / "world.json").write_text(json.dumps({"papers": {"P21": {
        "title": "Quillrank", "type": "method", "year": 2022, "venue": "SIGIR", "authors": ["A. Author"]}}}), encoding="utf-8")
    (seed / "questions" / "test.gold.json").write_text(json.dumps({"t01": {
        "family": "authored_lookup", "type": "lookup", "kind": "value", "tests": "easy", "question": "What nDCG@10?",
        "answer": "0.512", "answer_facts": ["F1"], "pool_facts": ["F1"],
        "facts": {"F1": {k: fact[k] for k in ("paper", "about", "measure", "on", "setting", "value", "shown", "spans", "where")}}}}),
        encoding="utf-8")
    (runs / "run1").mkdir(parents=True)
    (runs / "run1" / "scores.json").write_text(json.dumps({"gold": "/secret/path", "questions": 1, "arms": {"N": {
        "outcomes": {"fsc": 1}, "cost": {"calls": 2}, "median_seconds": 3.0, "tags": {}, "pool_shown": "1/1",
        "by_family": {"authored_lookup": {"fsc": 1}},
        "questions": {"t01": {"outcome": "fsc", "family": "authored_lookup", "text": "lookup: 0.512", "calls": 2}}}}}),
        encoding="utf-8")
    (runs / "run1" / "scores.md").write_text("# Scores\n", encoding="utf-8")
    monkeypatch.setattr(paths, "DATASET", dataset)
    monkeypatch.setattr(paths, "SEED", tmp_path / "seed")
    monkeypatch.setattr(library_api, "SCORES", runs)
    monkeypatch.setattr(library_api, "_cache", {})
    app = FastAPI()
    app.include_router(library_api.router, prefix="/api")
    return TestClient(app)


def test_corpora_and_papers(client: TestClient) -> None:
    assert client.get("/api/library/corpora").json() == [
        {"id": "webis100", "papers": 2, "has_facts": True, "question_sets": ["test"]}]
    assert client.get("/api/library/webis100/papers").json() == [
        {"id": "P1", "title": "Old paper", "type": "", "year": None, "venue": "", "facts": 1},
        {"id": "P21", "title": "Quillrank", "type": "method", "year": 2022, "venue": "SIGIR", "facts": 1}]
    assert client.get("/api/library/other/papers").status_code == 404
    assert client.get("/api/library/grow50/papers").status_code == 404      # not there yet


def test_paper_with_fact_spans(client: TestClient) -> None:
    p = client.get("/api/library/webis100/papers/P21").json()
    assert p["text"] == TEXT and p["authors"] == ["A. Author"]
    assert p["facts"] == [{"id": "F1", "kind": "result", "about": "Quillrank", "measure": "nDCG@10", "on": "Ved-Legal",
                           "setting": {"params": "default"}, "value": "0.512", "shown": "0.512", "table": "P21/T1",
                           "spans": [[AT, AT + 5]]}]
    old = client.get("/api/library/webis100/papers/P1").json()["facts"][0]       # the older fact layout
    assert (old["about"], old["measure"], old["value"], old["spans"]) == ("run1", "rank", "5", [[14, 20]])
    for bad in ("P3", "..", "%2E%2E", "P21%2F..%2F..%2Fseed"):
        assert client.get(f"/api/library/webis100/papers/{bad}").status_code == 404, bad


def test_questions_with_gold(client: TestClient) -> None:
    assert client.get("/api/library/webis100/questions").json() == [{"set": "test", "questions": 1, "types": {"lookup": 1}}]
    q = client.get("/api/library/webis100/questions/test").json()[0]
    assert (q["qid"], q["type"], q["answer"], q["tests"]) == ("t01", "lookup", "0.512", "easy")
    assert q["facts"][0]["role"] == "answer" and q["facts"][0]["paper"] == "P21" and q["facts"][0]["spans"] == [[AT, AT + 5]]
    assert client.get("/api/library/webis100/questions/nope").status_code == 404


def test_scores(client: TestClient) -> None:
    s = client.get("/api/library/scores/run1").json()
    assert s["questions"] == 1 and s["arms"]["N"]["outcomes"] == {"fsc": 1} and s["markdown"] == "# Scores\n"
    assert s["per_question"] == [{"qid": "t01", "family": "authored_lookup",
                                  "arms": {"N": {"outcome": "fsc", "text": "lookup: 0.512", "calls": 2}}}]
    assert "gold" not in s
    for bad in ("run9", "..", "%2E%2E"):
        assert client.get(f"/api/library/scores/{bad}").status_code == 404, bad
