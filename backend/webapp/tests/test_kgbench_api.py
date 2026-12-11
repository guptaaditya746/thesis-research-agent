"""/api/kgbench: collections, their papers and questions, the private gold with evidence offsets, and the answers
and scores of the answering systems. All from a made-up runs folder; a run can be half made."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from webapp import kgbench_api

PAPER_A = "# Paper A \U0001f600\n\n## Abstract\n\nThe passage model wins on long texts. The cause is not known.\n"
PAPER_B = "# Paper B\n\nA later study repeats the result.\n"
WIN, CAUSE = "The passage model wins on long texts.", "The cause is not known."


def put(file: Path, data: Any) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def span(text: str, quote: str) -> dict[str, Any]:
    return {"quote": quote, "start": text.index(quote), "end": text.index(quote) + len(quote)}      # Python offsets


@pytest.fixture
def runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "kgbench"
    done = root / "heldout_H03"                                    # a finished collection
    put(done / "public/papers/paper_a.md", PAPER_A)
    put(done / "public/papers/paper_b.md", PAPER_B)
    put(done / "public/questions.json", [{"id": "Q01", "question": "Which model wins on long texts?"},
                                        {"id": "Q02", "question": "Was the result repeated?"}])
    put(done / "private/idea.json", {"text": "Why do long texts hurt one model?", "options": {}})
    put(done / "private/manifest.json", {"status": "ok", "model": "claude-haiku-5-5", "seconds": 12.5, "counts": {
        "review_queue": 1, "questions_rejected_by_reason": {"no_valid_gold": 2, "gold_ambiguous": 1}}})
    put(done / "private/stages/world.json", {})
    put(done / "private/ledger.json", {
        "documents": {"PaperA": {"file": "public/papers/paper_a.md"}, "PaperB": {"file": "public/papers/paper_b.md"}},
        "evidence": [{"id": "E001", "paper_id": "PaperA", "section": "Abstract", **span(PAPER_A, WIN)},
                     {"id": "E002", "paper_id": "PaperA", "section": "Abstract", **span(PAPER_A, CAUSE)},
                     {"id": "E003", "paper_id": "PaperB", "section": "", "quote": "moved text", "start": 3, "end": 13}]})
    put(done / "private/gold.json", [{
        "question_id": "Q01", "category": "factual", "reference_answer": "The passage model.", "verdict": None, "min_papers": 1,
        "required_propositions": [{"id": "AP1", "meaning": "The passage model wins on long texts.", "evidence_sets": [["E001"], ["E003"]]}],
        "essential_qualifications": [{"text": "The cause is not known.", "evidence_sets": [["E002"]]}],
        "optional_context": [], "unjustified_conclusions": ["The passage model always wins."]}])
    put(done / "private/validation.json", {"statuses": {"Q01": {"status": "kept", "flags": ["gold_repaired"]}}})

    put(root / "making/public/papers/paper_a.md", PAPER_A)          # still being made: no manifest, no questions
    put(root / "making/private/idea.json", {"text": "A second idea"})
    for stage in ("world", "briefs", "papers"):
        put(root / f"making/private/stages/{stage}.json", {})
    put(root / "making/private/gold.json", '[{"question_id": "Q0')  # half written

    put(root / "broken/private/manifest.json", {"status": "failed", "failed_stage": "integrity", "error": "StageError: integrity"})
    put(root / "notes/readme.json", {})                             # not a collection: no public/ or private/

    # the collection's own downstream folder: an older number question set
    put(done / "downstream/N/setB/B01.json", {"qid": "B01", "question": "How many?", "sentence": "4.000 [P1/T1].",
                                              "status": "answered", "seconds": 8.0, "trace": [{"note": "inner steps"}]})
    put(done / "downstream/N/setB.score.json", {"system": "evqa-N", "totals": {"all": {"right": 1, "n": 1}}, "questions": {
        "B01": {"type": "lookup", "right": True, "checks": {"value": True}, "cited": {"f1": 1.0}}}})
    put(done / "downstream/private/setB.gold.json", {"questions": {"B01": {}}, "totals": {}})     # never read

    # an evaluation shared by two collections
    shared = root / "heldout_eval/practice"
    put(shared / "lib/private/status.json", {"H03": "ok", "H04": "ok"})
    put(shared / "N/answers/H03_Q01.json", {"qid": "H03_Q01", "sentence": "The passage model wins.", "status": "answered",
                                            "seconds": 9.4, "trace": [{"note": "inner steps"}]})
    put(shared / "N/answers/H04_Q01.json", {"qid": "H04_Q01", "sentence": "Another collection.", "status": "answered"})
    put(shared / "pqa/shard0/answers/H03_Q01.json", {"qid": "H03_Q01", "system": "paperqa2-agent", "answer": "It wins on long texts.",
                                                     "seconds": 120.0, "error": None, "contexts": [{"text": "chunk"}]})
    put(shared / "pqa/shard0/answers/H03_Q02.json", {"qid": "H03_Q02", "system": "paperqa2-agent", "answer": None,
                                                     "error": "TimeoutError: agent ran out of time"})
    put(shared / "pqa/shard0/run_info.json", {"system": "paperqa2-agent", "settings": {}})
    put(shared / "lib2/public/data/H03_Q01.json", {"qid": "H03_Q01", "answer": "a library copy, never an answer"})
    put(shared / "scorer_in/H03.N/Q01.json", {"qid": "Q01", "system": "evqa-N", "answer": "The passage model wins.", "status": "answered",
                                              "papers_opened": ["PaperA"], "passages": [], "seconds": 9.4})
    put(shared / "pqa2/shard0/answers/H03_Q02.json", {"qid": "H03_Q02", "system": "paperqa2-agent", "answer": None,
                                                      "error": "TimeoutError: agent ran out of time"})      # a second try
    put(shared / "scores/H03.cmp.json", {"paired_questions": 1, "questions": [{"question_id": "Q01", "base": False, "other": False}]})
    put(shared / "scores/H03.N.json", {"model": "nli", "summary": {
        "questions": 2, "answer_scorable": 1, "paper_scorable": 1, "retrieval_scorable": 1, "paper_pass": 1, "complete_evidence": 0,
        "median_find_recall": 0.5, "mean_claim_coverage": 1.0, "mean_caveat_coverage": 0.0, "answers_with_contradiction": 0,
        "answers_with_listed_overclaim": 0, "rubric_complete": 0}, "questions": {
        "Q01": {"scorable": True, "seconds": 9.4, "answer": {
            "text": "The passage model wins.", "claim_coverage": 1.0, "caveat_coverage": 0.0, "contradiction": False, "overclaim": False,
            "rubric_complete": False,
            "claims": [{"text": "The passage model wins on long texts.", "windows": [{"entailment": 0.9}], "entailment": True, "contradiction": False}],
            "caveats": [{"text": "The cause is not known.", "windows": [], "entailment": False, "contradiction": False}],
            "overclaims": [{"text": "The passage model always wins.", "windows": [], "entailment": False, "contradiction": False}]},
            "retrieval": {"paper_pass": True, "unneeded_papers": ["PaperB"], "find_recall": 0.5, "complete_evidence": False}},
        "Q02": {"scorable": False}}})
    put(shared / "scores/H04.N.json", {"summary": {"questions": 9, "rubric_complete": 9}, "questions": {"Q01": {"scorable": True}}})

    monkeypatch.setattr(kgbench_api, "RUNS", root)
    monkeypatch.setattr(kgbench_api, "EVAL_ROOTS", (root / "heldout_eval",))
    monkeypatch.setattr(kgbench_api, "_cache", {})
    monkeypatch.setattr(kgbench_api, "_walks", {})
    return root


@pytest.fixture
def client(runs: Path) -> TestClient:
    app = FastAPI()
    app.include_router(kgbench_api.router, prefix="/api")
    return TestClient(app)


def test_collections_with_status(client: TestClient) -> None:
    rows = {c["id"]: c for c in client.get("/api/kgbench/collections").json()}
    assert list(rows) == ["broken", "heldout_H03", "making"]                 # heldout_eval and notes are no collections
    done = rows["heldout_H03"]
    assert (done["status"], done["idea"], done["papers"], done["questions"], done["has_gold"]) == (
        "ok", "Why do long texts hurt one model?", 2, 2, True)
    assert (done["review_queue"], done["rejected"], done["stage"]) == (1, 3, None)
    making = rows["making"]                                                   # no manifest yet: the last finished step
    assert (making["status"], making["stage"], making["papers"], making["questions"], making["has_gold"]) == (
        "in_progress", "papers", 1, None, False)
    assert (rows["broken"]["status"], rows["broken"]["failed_stage"], rows["broken"]["papers"]) == ("failed", "integrity", 0)


def test_collection_with_papers_and_questions(client: TestClient) -> None:
    c = client.get("/api/kgbench/collections/heldout_H03").json()
    assert [(p["id"], p["file"], p["title"]) for p in c["papers"]] == [
        ("PaperA", "paper_a.md", "Paper A \U0001f600"), ("PaperB", "paper_b.md", "Paper B")]
    assert c["papers"][0]["text"] == PAPER_A
    assert c["questions"] == [{"id": "Q01", "question": "Which model wins on long texts?"}, {"id": "Q02", "question": "Was the result repeated?"}]
    assert "reference_answer" not in json.dumps(c)                            # the public view holds no gold
    half = client.get("/api/kgbench/collections/making").json()
    assert [p["id"] for p in half["papers"]] == ["PaperA"] and half["questions"] == []
    for bad in ("nope", "heldout_eval", "notes", "..", "%2E%2E", "heldout_H03%2Fprivate"):
        assert client.get(f"/api/kgbench/collections/{bad}").status_code == 404, bad


def test_gold_with_evidence_offsets(client: TestClient) -> None:
    g = client.get("/api/kgbench/collections/heldout_H03/gold").json()
    assert g["private"] is True and "inspection" in g["note"]
    q = g["questions"][0]
    assert (q["id"], q["category"], q["reference_answer"], q["flags"]) == ("Q01", "factual", "The passage model.", ["gold_repaired"])
    assert q["required_propositions"] == [{"id": "AP1", "text": "The passage model wins on long texts.", "evidence_sets": [["E001"], ["E003"]]}]
    assert q["essential_qualifications"] == [{"text": "The cause is not known.", "evidence_sets": [["E002"]]}]
    assert q["unjustified_conclusions"] == ["The passage model always wins."]
    e = g["evidence"]["E001"]                                                 # Python offsets: the emoji counts as one
    assert (e["paper"], e["section"], e["ok"]) == ("PaperA", "Abstract", True) and PAPER_A[e["start"]:e["end"]] == WIN
    assert g["evidence"]["E003"]["ok"] is False                               # the quote is no longer at that place
    assert client.get("/api/kgbench/collections/making/gold").status_code == 404      # half written: no gold yet
    assert client.get("/api/kgbench/collections/broken/gold").status_code == 404


def test_evaluation_per_question(client: TestClient) -> None:
    e = client.get("/api/kgbench/collections/heldout_H03/evaluation").json()
    assert e["private"] is True and e["questions"] == 2
    runs = {r["id"]: r for r in e["runs"]}
    assert sorted(runs) == ["practice", "setB"]
    practice = runs["practice"]
    assert practice["own_questions"] is True and [a["id"] for a in practice["arms"]] == ["N", "PaperQA2"]
    n, pqa = practice["arms"]
    assert (n["scored"], n["format"], n["rubric_complete"], n["paper_pass"], n["questions"], n["answers"]) == (True, "kgbench", 0, 1, 2, 1)
    assert n["report"] == "heldout_eval/practice/scores/H03.N.json"     # not H04's report
    assert (pqa["scored"], pqa["answers"], pqa["format"]) == (False, 2, None)
    q1, q2 = practice["questions"]
    assert (q1["id"], q1["question"]) == ("Q01", "Which model wins on long texts?")
    assert q1["arms"]["N"]["answer"] == "The passage model wins." and q1["arms"]["N"]["seconds"] == 9.4
    score = q1["arms"]["N"]["score"]
    assert (score["scorable"], score["paper_pass"], score["find_recall"], score["claim_coverage"], score["caveat_coverage"],
            score["rubric_complete"], score["unneeded_papers"]) == (True, True, 0.5, 1.0, 0.0, False, ["PaperB"])
    assert score["claims"] == [{"text": "The passage model wins on long texts.", "entailment": True, "contradiction": False}]
    assert score["caveats"][0]["entailment"] is False
    assert q1["arms"]["PaperQA2"] == {"answer": "It wins on long texts.", "status": None, "error": None, "seconds": 120.0, "score": None}
    assert "N" not in q2["arms"]                              # the report lists Q02, but N was never asked it
    assert q2["arms"]["PaperQA2"]["error"] == "TimeoutError: agent ran out of time" and q2["arms"]["PaperQA2"]["status"] == "error"
    text = json.dumps(e)
    assert "inner steps" not in text and "chunk" not in text and "Another collection" not in text

    old = runs["setB"]                                                        # the older number scorer, own question ids
    assert old["own_questions"] is False and old["arms"][0]["format"] == "numbers" and old["arms"][0]["right"] == 1
    row = old["questions"][0]
    assert (row["id"], row["question"], row["arms"]["N"]["answer"]) == ("B01", "How many?", "4.000 [P1/T1].")
    assert row["arms"]["N"]["score"] == {"format": "numbers", "scorable": True, "right": True, "checks": {"value": True},
                                         "cited_f1": 1.0, "type": "lookup"}


def test_not_run_yet_and_overview(client: TestClient) -> None:
    assert client.get("/api/kgbench/collections/making/evaluation").json()["runs"] == []
    assert client.get("/api/kgbench/collections/nope/evaluation").status_code == 404
    rows = {r["id"]: r for r in client.get("/api/kgbench/evaluation").json()}
    assert rows["making"]["runs"] == [] and rows["broken"]["runs"] == []
    practice = next(r for r in rows["heldout_H03"]["runs"] if r["id"] == "practice")
    assert [(a["id"], a["scored"]) for a in practice["arms"]] == [("N", True), ("PaperQA2", False)]
    assert "questions" not in practice                                        # totals only, no answers


def test_reads_only(runs: Path, client: TestClient) -> None:
    before = sorted(p for p in runs.rglob("*"))
    for path in ("collections", "collections/heldout_H03", "collections/heldout_H03/gold", "collections/heldout_H03/evaluation", "evaluation"):
        assert client.get(f"/api/kgbench/{path}").status_code == 200
        assert client.post(f"/api/kgbench/{path}", json={}).status_code == 405
    assert sorted(p for p in runs.rglob("*")) == before


def test_raw_view_claims_with_cited_passages() -> None:
    record = {"answer": {"answer": "A.", "status": "answered", "unresolved": ["open?"], "claims": [
        {"claim_id": "C1", "text": "t", "type": "reported", "evidence_ids": ["E7", "E9"], "derivation_id": None}]},
        "evidence": [{"evidence_id": "E7", "document_id": "P1", "start_char": 3, "end_char": 9, "start_line": 2, "end_line": 2, "text": "x" * 700},
                     {"evidence_id": "E8", "document_id": "P2", "text": "unused"}]}
    view = kgbench_api.raw_view(record)
    assert view["unresolved"] == ["open?"]
    (claim,) = view["claims"]
    assert (claim["id"], claim["text"], claim["type"]) == ("C1", "t", "reported")
    (cite,) = claim["cites"]                                    # E9 was never shown: no cite
    assert (cite["evidence_id"], cite["paper"], cite["start"], cite["end"], cite["start_line"], cite["end_line"]) == ("E7", "P1", 3, 9, 2, 2)
    assert len(cite["quote"]) == 600
    assert kgbench_api._answer(None, None).get("claims") is None
    plain = kgbench_api.raw_view({"answer": "text", "evidence": []})
    assert plain["claims"] is None and plain["unresolved"] is None
