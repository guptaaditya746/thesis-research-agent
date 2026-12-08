"""/api/evqa/runs: list and read run folders under a tmp runs root; refuse anything that is not a direct child."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from webapp import evqa_runs_api
from webapp.evqa_runs_api import router


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    r = tmp_path / "runs" / "evqa"
    run = r / "slice1-abc"
    (run / "Q1").mkdir(parents=True)
    (run / "config.yaml").write_text("name: slice1\ndomain: webis\nclosed_book: true\n", encoding="utf-8")
    (run / "events.jsonl").write_text("".join(json.dumps({"i": i}) + "\n" for i in range(300)), encoding="utf-8")
    (run / "Q1" / "spec.json").write_text(json.dumps({"qid": "Q1"}), encoding="utf-8")
    (run / "Q1" / "find.jsonl").write_text("", encoding="utf-8")
    (run / "Q1" / "rows.jsonl").write_text('{"paper": "P1"}\nnot json\n', encoding="utf-8")
    (r / "other").mkdir()
    (r / "llm-cache.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "runs" / "secret").mkdir()
    monkeypatch.setattr(evqa_runs_api, "RUNS_ROOT", r)
    return r


def client() -> TestClient:
    app = FastAPI()
    app.include_router(router, prefix="/api")
    return TestClient(app)


def test_list_and_detail(root: Path) -> None:
    c = client()
    runs = {r["run_id"]: r for r in c.get("/api/evqa/runs").json()}
    assert set(runs) == {"slice1-abc"}                       # "other" has no config.yaml: not a run
    assert runs["slice1-abc"]["label"] == "closed-book" and runs["slice1-abc"]["kind"] == "run"
    assert runs["slice1-abc"]["score"] is None
    assert runs["slice1-abc"]["name"] == "slice1" and runs["slice1-abc"]["closed_book"]
    assert not runs["slice1-abc"]["has_eval"]
    (root / "slice1-abc" / "eval.json").write_text(json.dumps({"totals": {"l1": 0.0}}), encoding="utf-8")
    d = c.get("/api/evqa/runs/slice1-abc").json()
    assert d["config"]["name"] == "slice1" and d["eval"]["totals"]["l1"] == 0.0
    assert len(d["events"]) == 200 and d["events"][-1] == {"i": 299}
    q = d["questions"]["Q1"]
    assert q["spec"] == {"qid": "Q1"} and q["find"] == [] and q["answer"] is None
    assert q["rows"][0] == {"paper": "P1"} and "_error" in q["rows"][1]


def test_refuses_paths_outside_the_root(root: Path) -> None:
    c = client()
    for bad in ("nope", "..", "...", "%2E%2E", "..%2Fsecret", "llm-cache.jsonl", "slice1-abc%2FQ1"):
        assert c.get(f"/api/evqa/runs/{bad}").status_code == 404, bad


def test_missing_root_lists_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(evqa_runs_api, "RUNS_ROOT", tmp_path / "none")
    assert client().get("/api/evqa/runs").json() == []


def test_baseline_run(root: Path) -> None:
    run = root / "practice-pqa-rag-abc"
    (run / "Q1").mkdir(parents=True)
    (run / "baseline" / "answers").mkdir(parents=True)
    (run / "config.yaml").write_text("name: practice-pqa-rag\ndomain: webis\nsplit: practice\n"
                                     "system: paperqa2-rag\n", encoding="utf-8")
    (run / "Q1" / "answer_text.json").write_text(json.dumps({"qid": "Q1", "text": "-0.5 pp"}), encoding="utf-8")
    (run / "Q1" / "claims.json").write_text(json.dumps({"qid": "Q1", "claims": []}), encoding="utf-8")
    c = client()
    runs = {r["run_id"]: r for r in c.get("/api/evqa/runs").json()}
    assert runs["practice-pqa-rag-abc"]["system"] == "paperqa2-rag" and runs["slice1-abc"]["system"] == "evqa"
    d = c.get("/api/evqa/runs/practice-pqa-rag-abc").json()
    assert set(d["questions"]) == {"Q1"}                     # baseline/ is not a question
    q = d["questions"]["Q1"]
    assert q["answer_text"]["text"] == "-0.5 pp" and q["claims"] == {"qid": "Q1", "claims": []}
    assert q["answer"] is None and q["spec"] is None


def test_labels_kinds_and_score_in_the_list(root: Path) -> None:
    def make(name: str, cfg: str, totals: dict | None = None) -> None:
        (root / name).mkdir()
        (root / name / "config.yaml").write_text(cfg, encoding="utf-8")
        if totals is not None:
            (root / name / "eval.json").write_text(json.dumps({"totals": totals}), encoding="utf-8")
    make("webis-test-ours-aa", "domain: webis\nmode: benchmark\nsplit: test\nsystem: null\n", {"l3_text": 0.34})
    make("webis-test-pqa-agent-bb", "domain: webis\nmode: benchmark\nsystem: paperqa2-agent\n"
         "baseline:\n  settings:\n    agent_type: ToolSelector\n")
    make("webis-test-pqa-agent-fixed-cc", "domain: webis\nmode: benchmark\nsystem: paperqa2-agent\n"
         "baseline:\n  settings:\n    agent_type: fake\n")
    make("ask-webis-1-dd", "domain: webis\nmode: presentation\n")
    (root / "webis-logs").mkdir()
    (root / "archive" / "old-run").mkdir(parents=True)
    runs = {r["run_id"]: r for r in client().get("/api/evqa/runs").json()}
    assert "webis-logs" not in runs and "archive" not in runs
    assert {k: (v["label"], v["kind"]) for k, v in runs.items() if k != "slice1-abc"} == {
        "webis-test-ours-aa": ("ours", "bench"), "webis-test-pqa-agent-bb": ("pqa-agent", "bench"),
        "webis-test-pqa-agent-fixed-cc": ("pqa-agent-fixed", "bench"), "ask-webis-1-dd": ("ours", "ask")}
    assert runs["webis-test-ours-aa"]["score"] == 0.34 and runs["webis-test-ours-aa"]["split"] == "test"


def test_each_question_gets_its_own_events(root: Path) -> None:
    lines = [{"qid": "Q1", "step": "spec", "kind": "end", "data": {"llm": {"requests": 4}}}]
    lines += [{"qid": "Q9", "step": "find", "kind": "info", "data": {}} for _ in range(400)]   # pushes Q1 out of the tail
    (root / "slice1-abc" / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in lines), encoding="utf-8")
    d = client().get("/api/evqa/runs/slice1-abc").json()
    assert all(e["qid"] == "Q9" for e in d["events"]) and len(d["events"]) == 200
    assert d["questions"]["Q1"]["events"] == [lines[0]]


def test_per_question_scores_come_from_eval_text(root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A benchmark run: eval.json has totals only; eval_text.json has the questions. The Ask pane's folder is no question."""
    from evqa import scoring
    qdir = tmp_path / "dataset" / "webis" / "questions"
    qdir.mkdir(parents=True)
    (qdir / "test.jsonl").write_text(json.dumps({"qid": "Q-b-01", "type": "best", "split": "test", "question": "Which?",
                                                 "answerable": True, "intent_card": []}) + "\n", encoding="utf-8")
    gold = {"qid": "Q-b-01", "answer": {"columns": [], "table": [
        {"row": "R-1", "paper": "P1", "cells": {"candidate": "Case A"}, "value": "22", "unit": "pages"}],
        "entities": [{"id": "D3", "label": "Case B", "row": "P2:D3-x-D2"}]}}
    monkeypatch.setattr(evqa_runs_api, "DATASET", tmp_path / "dataset")
    monkeypatch.setattr(scoring, "gold", lambda d: {"Q-b-01": gold})
    run = root / "webis-test-ours-aa"
    (run / "Q-b-01").mkdir(parents=True)
    (run / "ask").mkdir()
    (run / "config.yaml").write_text("domain: webis\nmode: benchmark\nsplit: test\n", encoding="utf-8")
    (run / "eval.json").write_text(json.dumps({"run_id": run.name, "totals": {
        "l3_text": 0.5, "l3_text_exact": 0, "per_type": {"best": {"l3_text": 0.5}}}}), encoding="utf-8")
    c = client()
    assert c.get(f"/api/evqa/runs/{run.name}").json()["eval"].get("questions") is None      # no eval_text.json yet
    (run / "eval_text.json").write_text(json.dumps({"totals": {"per_type": {"best": {"questions": 1, "l3_text": 0.5, "exact": 0}}},
        "questions": {"Q-b-01": {"claims": 2, "dropped": 0, "score": 0.5, "exact": False, "recall": 0.5, "precision": 1.0,
                                 "matched": {"R-1": True, "P2:D3-x-D2": False}}}}), encoding="utf-8")
    d = c.get(f"/api/evqa/runs/{run.name}").json()
    assert set(d["questions"]) == {"Q-b-01"}
    ev = d["eval"]
    q = ev["questions"]["Q-b-01"]
    assert ev["text_only"] and ev["totals"]["questions"] == 1
    assert ev["totals"]["per_type"]["best"] == {"questions": 1, "l3_text": 0.5, "exact": 0}
    assert q["type"] == "best" and q["facts"] == [] and q["question"] == "Which?"
    assert q["l3_text"]["score"] == 0.5 and q["l3_text"]["recall"] == 0.5 and q["l3_text"]["claims"] == 2
    assert q["targets"] == [{"id": "R-1", "truth": "Case A: 22 pages", "found": True},
                            {"id": "P2:D3-x-D2", "truth": "Case B", "found": False}]


def test_eval_with_its_own_questions_is_left_alone(root: Path) -> None:
    run = root / "slice1-abc"
    (run / "eval.json").write_text(json.dumps({"totals": {"l1": 1}, "questions": {"Q1": {"qid": "Q1", "facts": []}}}), encoding="utf-8")
    (run / "eval_text.json").write_text(json.dumps({"questions": {"Q1": {"score": 1.0}}}), encoding="utf-8")
    ev = client().get("/api/evqa/runs/slice1-abc").json()["eval"]
    assert ev["questions"] == {"Q1": {"qid": "Q1", "facts": []}} and "text_only" not in ev
