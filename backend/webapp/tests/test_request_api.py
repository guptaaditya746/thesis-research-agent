"""/api/requests: the New papers form is checked by the grower's own code (plan only) and saved; no paper is written
and no model is called."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from webapp import paper_api, request_api
from webapp.app import create_app
from webapp.settings import Settings

FORM = {
    "id": "r1-legal", "method": "Quillrank", "followup": "Vexmora",
    "benchmarks": ["Ved-Legal", "Mor-Patents", "Tal-Forum"], "baselines": ["Kessnet", "Orbdex", "Pellora"],
    "measures": ["nDCG@10", "MRR@10"], "depth": 100, "year": 2022, "notes": "Legal search needs exact matching.",
    "questions": [
        {"type": "lookup", "question": "What nDCG@10 does Quillrank-large reach on Ved-Legal?", "system": "Quillrank-large",
         "on": "Ved-Legal", "measure": "nDCG@10", "setting": "default", "answer": "0.512"},
        {"type": "difference", "question": "How much higher is Quillrank-large than BM25 on Ved-Legal?",
         "system": "Quillrank-large", "vs": "BM25", "on": "Ved-Legal", "measure": "nDCG@10", "answer": "0.140"},
        {"type": "best", "question": "Which system has the best MRR@10 on Mor-Patents?", "on": "Mor-Patents",
         "measure": "MRR@10", "answer": "Vexmora-large"},
        {"type": "trend", "question": "How does nDCG@10 change with more candidates?", "system": "Quillrank-large",
         "on": "Ved-Legal", "measure": "nDCG@10", "answer": "peak"},
        {"type": "list", "question": "Which systems reach an MRR@10 of at least 0.600 on Ved-Legal?", "on": "Ved-Legal",
         "measure": "MRR@10", "above": 0.6, "answer": ["Quillrank-large", "Vexmora-large", "Kessnet"]}],
}


def no_writing(*_a, **_k):
    raise AssertionError("checking a form must not write a paper or call the model")


@pytest.fixture
def client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setattr(request_api, "REQUESTS", tmp_path / "requests")
    monkeypatch.setattr(paper_api.cli, "claude", no_writing)
    monkeypatch.setattr(paper_api.write_, "write_paper", no_writing)
    return TestClient(create_app(Settings(WEBAPP_DIST=str(tmp_path / "none"))))  # type: ignore[call-arg]


def check(c: TestClient, form: dict, **more) -> dict:
    r = c.post("/api/requests/check", json={"request": form, **more})
    assert r.status_code == 200, r.text
    return r.json()


def test_a_good_form_holds_and_nothing_is_saved_unasked(client: TestClient, tmp_path: Path) -> None:
    out = check(client, FORM)
    assert out["ok"] is True and out["problems"] == [] and out["message"] == "all 5 answers hold"
    assert [p["type"] for p in out["papers"]] == ["method", "method", "comparison"] and "Quillrank" in out["papers"][0]["title"]
    assert out["saved"] is None and not (tmp_path / "requests").exists()


def test_form_problems_come_back_as_a_list(client: TestClient) -> None:
    bad = copy.deepcopy(FORM)
    bad["measures"] = ["nDCG@10", "F1"]
    bad["questions"][2]["answer"] = "Nobody"
    out = check(client, bad)
    assert out["ok"] is False and out["papers"] == []
    assert any("unknown measure F1" in p for p in out["problems"])
    assert any(p.startswith("question 3: the answer must be one of the systems") for p in out["problems"])

    twice = copy.deepcopy(FORM)
    twice["baselines"][1] = "Kessnet"
    del twice["questions"][0]["system"]
    out = check(client, twice)
    assert "each name may be used once: Kessnet" in out["problems"]
    assert "question 1: a lookup question needs 'system'" in out["problems"]


def test_answers_that_clash_are_refused(client: TestClient) -> None:
    bad = copy.deepcopy(FORM)
    bad["questions"].append({**FORM["questions"][0], "question": "Again: what nDCG@10?", "answer": "0.300"})
    out = check(client, bad, save=True)
    assert out["ok"] is False and out["saved"] is None
    assert len(out["problems"]) == 1 and "two answers need different values for Quillrank-large" in out["problems"][0]

    best = copy.deepcopy(FORM)                      # BM25 is the best system, yet Quillrank-large beats it by 0.140
    best["questions"][2] = {"type": "best", "question": "Which system is best on Ved-Legal?", "on": "Ved-Legal",
                            "measure": "nDCG@10", "answer": "BM25"}
    out = check(client, best)
    assert out["ok"] is False and out["problems"] and all(p.startswith("answer clash: ") for p in out["problems"])


def test_save_writes_the_form_once(client: TestClient, tmp_path: Path) -> None:
    out = check(client, FORM, save=True)
    file = tmp_path / "requests" / "r1-legal.json"
    assert out["ok"] is True and out["saved"] == str(file)
    assert json.loads(file.read_text(encoding="utf-8")) == FORM
    assert client.post("/api/requests/check", json={"request": FORM, "save": True}).status_code == 409
    assert check(client, {**FORM, "year": 2023}, save=True, overwrite=True)["saved"] == str(file)
    listed = client.get("/api/requests").json()
    assert [f["id"] for f in listed["saved"]] == ["r1-legal"] and listed["saved"][0]["year"] == 2023
    assert "nDCG@10" in listed["measures"] and listed["depths"] == [50, 100, 200]


def test_a_bad_id_or_shape_is_a_422(client: TestClient) -> None:
    for form in ({**FORM, "id": "../x"}, {**FORM, "id": "Has Space"}, {**FORM, "benchmarks": "Ved-Legal"},
                 {k: v for k, v in FORM.items() if k != "method"}):
        assert client.post("/api/requests/check", json={"request": form}).status_code == 422
