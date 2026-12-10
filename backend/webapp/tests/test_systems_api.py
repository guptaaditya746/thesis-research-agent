"""/api/systems: what is started for a run of N and PaperQA2, the checks before it, and the per-question progress
read from the run's files. The subprocess and squeue are replaced: no system, no model and no scorer runs here.
Also the library builder of experiments/kgbench-eval: only public files reach the systems."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from webapp import jobs, kgbench_api, systems_api
from webapp.tests.test_generate_api import FakeJobs, put

SECRET = "GOLD-ONLY reference answer"


def collection(root: Path, name: str, status: str = "ok", questions: int = 3) -> None:
    put(root / name / "public/papers/paper_a.md", f"# {name} A\n\nText of paper A.\n")
    put(root / name / "public/papers/paper_b.md", f"# {name} B\n\nText of paper B.\n")
    put(root / name / "public/questions.json", [{"id": f"Q{i:02d}", "question": f"Question {i} of {name}?"} for i in range(1, questions + 1)])
    put(root / name / "private/manifest.json", {"status": status})
    put(root / name / "private/ledger.json", {"documents": {"PaperA": {"file": "public/papers/paper_a.md"}, "PaperB": {"file": "public/papers/paper_b.md"}}})
    put(root / name / "private/gold.json", [{"question_id": "Q01", "reference_answer": SECRET}])


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeJobs:
    f = FakeJobs()
    for name in ("start", "alive", "stop"):
        monkeypatch.setattr(jobs, name, getattr(f, name))
    runs = tmp_path / "kgbench"
    monkeypatch.setattr(systems_api, "RUNS", runs)
    monkeypatch.setattr(systems_api, "EVALS", runs / "eval")
    monkeypatch.setattr(systems_api, "_cells", {})
    monkeypatch.setattr(systems_api, "gpu_job", lambda: {"slurm_job": "12195", "available": True, "reason": ""})
    monkeypatch.setattr(kgbench_api, "RUNS", runs)
    monkeypatch.setattr(kgbench_api, "EVAL_ROOTS", (runs / "eval",))
    monkeypatch.setattr(kgbench_api, "_cache", {})
    monkeypatch.setattr(kgbench_api, "_walks", {})
    collection(runs, "heldout_H03")
    collection(runs, "my_run", questions=2)
    collection(runs, "broken", status="failed")
    put(runs / "making/public/questions.json", [{"id": "Q01", "question": "?"}])     # no manifest yet
    return f


@pytest.fixture
def client(fake: FakeJobs) -> TestClient:
    app = FastAPI()
    app.include_router(systems_api.router, prefix="/api")
    app.include_router(kgbench_api.router, prefix="/api")
    return TestClient(app)


def test_start_writes_the_request_and_starts_the_pipeline(client: TestClient, fake: FakeJobs, tmp_path: Path) -> None:
    first = client.get("/api/systems").json()
    assert first["busy"] is None and first["pqa"]["available"] is True and first["jobs"] == []
    r = client.post("/api/systems/runs", json={"collections": ["heldout_H03", "my_run"], "questions": {"my_run": ["Q02"]},
                                               "systems": ["N", "PaperQA2"]})
    assert r.status_code == 200
    run_id = r.json()["id"]
    run_dir = tmp_path / "kgbench" / "eval" / run_id
    assert run_id.startswith("run_") and len(fake.started) == 1
    assert fake.started[0]["cmd"] == [sys.executable, str(systems_api.SCRIPT), str(run_dir)] and systems_api.SCRIPT.is_file()
    assert fake.started[0]["log"] == run_dir / "run_eval.log"
    assert json.loads((run_dir / "request.json").read_text()) == {
        "collections": ["heldout_H03", "my_run"], "questions": {"my_run": ["Q02"]}, "systems": ["N", "PaperQA2"],
        "parallel": 10, "shards": 4, "slurm_job": "12195"}

    again = client.post("/api/systems/runs", json={"collections": ["my_run"], "systems": ["N"]})
    assert again.status_code == 409 and run_id in again.json()["detail"] and len(fake.started) == 1
    overview = client.get("/api/systems").json()
    assert overview["busy"] == run_id and overview["jobs"][0]["collections"] == ["heldout_H03", "my_run"]

    view = client.get(f"/api/systems/runs/{run_id}").json()                   # before the script wrote anything
    assert (view["state"], view["systems"], view["questions"], view["can_cancel"]) == ("running", ["N", "PaperQA2"], [], True)
    assert [(s["id"], s["state"]) for s in view["steps"]] == [("library", "waiting"), ("N", "waiting"), ("PaperQA2", "waiting"), ("score", "waiting")]

    assert client.post(f"/api/systems/runs/{run_id}/cancel").json()["state"] == "cancelled" and fake.stopped == [4000]
    assert client.post(f"/api/systems/runs/{run_id}/cancel").status_code == 409
    assert client.get("/api/systems").json()["busy"] is None


def test_requests_that_cannot_run(client: TestClient, fake: FakeJobs, monkeypatch: pytest.MonkeyPatch) -> None:
    def post(**body: Any) -> Any:
        return client.post("/api/systems/runs", json={"collections": ["my_run"], "systems": ["N"], **body})
    for body, code in (({"collections": ["nope"]}, 400), ({"collections": ["broken"]}, 400), ({"collections": ["making"]}, 400),
                       ({"collections": ["../my_run"]}, 400), ({"collections": ["my_run", "my_run"]}, 400),
                       ({"questions": {"my_run": ["Q09"]}}, 400), ({"questions": {"my_run": []}}, 400),
                       ({"questions": {"heldout_H03": ["Q01"]}}, 400), ({"collections": []}, 422), ({"systems": []}, 422),
                       ({"systems": ["GPT"]}, 422), ({"parallel": 500}, 422)):
        assert post(**body).status_code == code, body
    monkeypatch.setattr(systems_api, "gpu_job", lambda: {"slurm_job": "12195", "available": False,
                                                        "reason": "Slurm job 12195 is gone. PaperQA2 needs its GPU for the embedding, so it is switched off."})
    gone = post(systems=["N", "PaperQA2"])
    assert gone.status_code == 409 and "Slurm job 12195 is gone" in gone.json()["detail"]
    assert fake.started == []
    assert post(systems=["N"]).status_code == 200                              # N needs no GPU
    assert client.get("/api/systems").json()["pqa"]["available"] is False


def test_progress_per_question_and_the_evaluation_page(client: TestClient, fake: FakeJobs, tmp_path: Path) -> None:
    run_id = client.post("/api/systems/runs", json={"collections": ["heldout_H03", "my_run"], "systems": ["N", "PaperQA2"]}).json()["id"]
    run = tmp_path / "kgbench" / "eval" / run_id
    # what experiments/kgbench-eval/run_eval.py writes, at a moment when both systems are at work
    qids = ["H03_Q01", "H03_Q02", "H03_Q03", "C01_Q01", "C01_Q02"]
    put(run / "lib/public/questions.jsonl", "".join(json.dumps({"qid": q, "question": f"Text of {q}?"}) + "\n" for q in qids))
    put(run / "lib/private/map.json", {"papers": {}, "questions": {q: {"collection": q[:3], "orig": q[4:]} for q in qids}})
    put(run / "lib/private/collections.json", {"H03": "heldout_H03", "C01": "my_run"})
    put(run / "lib/private/status.json", {"H03": "ok", "C01": "ok"})
    put(run / "job.json", {"state": "running", "started": 1000.0, "steps": {
        "library": {"state": "done", "started": 1000.0, "ended": 1004.0}, "N": {"state": "running", "started": 1004.0},
        "PaperQA2": {"state": "running", "started": 1004.0}}})
    put(run / "request.json", {**json.loads((run / "request.json").read_text()), "parallel": 2, "shards": 2})
    put(run / "N/answers/H03_Q01.json", {"qid": "H03_Q01", "status": "answered", "sentence": "N says " + "x" * 700, "seconds": 9.4,
                                        "cost": {"total": {"prompt_tokens": 9000, "completion_tokens": 1000}}, "trace": [{"note": "inner steps"}]})
    put(run / "N/answers/H03_Q02.json", {"qid": "H03_Q02", "status": "error", "sentence": "TimeoutError: api_key=abc123456", "seconds": 0})
    put(run / "pqa/q0.jsonl", "".join(json.dumps({"qid": q}) + "\n" for q in qids[0::2]))
    put(run / "pqa/q1.jsonl", "".join(json.dumps({"qid": q}) + "\n" for q in qids[1::2]))
    put(run / "pqa/shard0/answers/H03_Q01.json", {"qid": "H03_Q01", "system": "paperqa2-agent", "answer": "PaperQA2 says so.", "error": None,
                                                  "tokens": {"prompt": 30000, "completion": 5000}, "seconds": 52.2, "contexts": [{"text": "chunk"}]})

    view = client.get(f"/api/systems/runs/{run_id}").json()
    assert view["state"] == "running" and view["collections"] == [{"key": "H03", "run": "heldout_H03"}, {"key": "C01", "run": "my_run"}]
    assert [(s["id"], s["state"]) for s in view["steps"]] == [("library", "done"), ("N", "running"), ("PaperQA2", "running"), ("score", "waiting")]
    assert view["steps"][0]["seconds"] == 4.0
    rows = {r["qid"]: r for r in view["questions"]}
    assert list(rows) == qids and (rows["C01_Q02"]["collection"], rows["C01_Q02"]["id"], rows["C01_Q02"]["question"]) == ("my_run", "Q02", "Text of C01_Q02?")
    n = {q: rows[q]["systems"]["N"]["state"] for q in qids}
    assert n == {"H03_Q01": "answered", "H03_Q02": "error", "H03_Q03": "running", "C01_Q01": "running", "C01_Q02": "queued"}   # 2 at a time
    pqa = {q: rows[q]["systems"]["PaperQA2"]["state"] for q in qids}
    assert pqa == {"H03_Q01": "answered", "H03_Q02": "running", "H03_Q03": "running", "C01_Q01": "queued", "C01_Q02": "queued"}  # one per shard
    first = rows["H03_Q01"]["systems"]["N"]
    assert (len(first["answer"]), first["more"], first["tokens"], first["seconds"]) == (600, True, 10000, 9.4)
    assert rows["H03_Q02"]["systems"]["N"]["error"] == "TimeoutError: [hidden]"
    assert rows["H03_Q01"]["systems"]["PaperQA2"]["tokens"] == 35000
    assert view["totals"] == {"questions": 5, "systems": {
        "N": {"answered": 1, "errors": 1, "scored": 0, "complete": 0, "tokens": 10000, "seconds": 9.4},
        "PaperQA2": {"answered": 1, "errors": 0, "scored": 0, "complete": 0, "tokens": 35000, "seconds": 52.2}}}
    text = json.dumps(view)
    assert "inner steps" not in text and "chunk" not in text and SECRET not in text

    # the run ends: scores exist, the process is gone
    put(run / "scores/H03.N.json", {"summary": {"questions": 3, "rubric_complete": 1, "answer_scorable": 1}, "questions": {
        "Q01": {"scorable": True, "answer": {"text": "N says", "rubric_complete": True, "claim_coverage": 1.0, "caveat_coverage": 1.0,
                                             "claims": [], "caveats": [], "overclaims": []},
                "retrieval": {"paper_pass": True, "find_recall": 0.5}}, "Q02": {"scorable": False}, "Q03": {"scorable": False}}})
    put(run / "job.json", {"state": "failed", "started": 1000.0, "ended": 1100.0, "scored_on": "gpu", "steps": {
        "library": {"state": "done", "started": 1000.0, "ended": 1004.0}, "N": {"state": "done", "started": 1004.0, "ended": 1050.0},
        "PaperQA2": {"state": "failed", "started": 1004.0, "ended": 1060.0, "error": "RuntimeError: run_pqa.sh ended with code 1"},
        "score": {"state": "done", "started": 1060.0, "ended": 1100.0}}})
    fake.live.clear()
    view = client.get(f"/api/systems/runs/{run_id}").json()
    rows = {r["qid"]: r for r in view["questions"]}
    assert view["state"] == "failed" and view["can_cancel"] is False and view["scored_on"] == "gpu"
    assert view["steps"][2]["error"] == "RuntimeError: run_pqa.sh ended with code 1"
    scored = rows["H03_Q01"]["systems"]["N"]
    assert scored["state"] == "scored" and scored["score"] == {"rubric_complete": True, "claim_coverage": 1.0, "caveat_coverage": 1.0,
                                                               "paper_pass": True, "find_recall": 0.5}
    assert rows["H03_Q03"]["systems"]["N"]["state"] == "missing" and rows["C01_Q01"]["systems"]["PaperQA2"]["state"] == "missing"
    assert view["totals"]["systems"]["N"]["scored"] == 1 and view["totals"]["systems"]["N"]["complete"] == 1

    # the same files are what the Evaluation page reads: the run is one evaluation of each collection it holds
    mine = client.get("/api/kgbench/collections/heldout_H03/evaluation").json()["runs"]
    assert [r["id"] for r in mine] == [run_id] and [a["id"] for a in mine[0]["arms"]] == ["N", "PaperQA2"]
    assert mine[0]["arms"][0]["rubric_complete"] == 1 and mine[0]["questions"][0]["arms"]["N"]["score"]["rubric_complete"] is True
    assert "N" not in mine[0]["questions"][2]["arms"]                          # Q03 was never answered
    assert client.get("/api/kgbench/collections/my_run/evaluation").json()["runs"] == []     # asked, but nothing answered: not run yet
    put(run / "N/answers/C01_Q01.json", {"qid": "C01_Q01", "status": "answered", "sentence": "An answer for my_run.", "seconds": 3})
    kgbench_api._walks.clear()
    other = client.get("/api/kgbench/collections/my_run/evaluation").json()["runs"]
    assert [r["id"] for r in other] == [run_id] and other[0]["questions"][0]["arms"]["N"]["answer"] == "An answer for my_run."
    assert client.get("/api/kgbench/collections/broken/evaluation").json()["runs"] == []
    for bad in ("nope", "%2E%2E", "lib%2F..", "heldout_H03"):                  # ("/runs/.." is the list address for a client)
        assert client.get(f"/api/systems/runs/{bad}").status_code == 404, bad


def test_the_library_holds_public_files_only(tmp_path: Path, fake: FakeJobs) -> None:
    script = systems_api.SCRIPT.parent / "build_library.py"
    put(tmp_path / "req.json", {"questions": {"my_run": ["Q02"]}})
    lib = tmp_path / "lib"
    done = subprocess.run([sys.executable, str(script), str(lib), "--collections", "heldout_H03,my_run", "--runs", str(tmp_path / "kgbench"),
                           "--questions", str(tmp_path / "req.json")], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    asked = [json.loads(line) for line in (lib / "public/questions.jsonl").read_text().splitlines()]
    assert asked == [{"qid": "H03_Q01", "question": "Question 1 of heldout_H03?"}, {"qid": "H03_Q02", "question": "Question 2 of heldout_H03?"},
                     {"qid": "H03_Q03", "question": "Question 3 of heldout_H03?"}, {"qid": "C01_Q02", "question": "Question 2 of my_run?"}]
    assert json.loads((lib / "private/collections.json").read_text()) == {"H03": "heldout_H03", "C01": "my_run"}
    assert (lib / "public/data/dataset/heldout/C01_PaperB/paper.md").read_text() == "# my_run B\n\nText of paper B.\n"
    assert (lib / "public/pqa_data/H03papera/paper.md").is_file()
    public = sorted(str(p.relative_to(lib / "public")) for p in (lib / "public").rglob("*") if p.is_file())
    assert len(public) == 9 and all(p.endswith("paper.md") or p == "questions.jsonl" for p in public)
    assert not any(SECRET in p.read_text() for p in (lib / "public").rglob("*") if p.is_file())
    refused = subprocess.run([sys.executable, str(script), str(tmp_path / "lib2"), "--collections", "broken", "--runs", str(tmp_path / "kgbench")],
                             capture_output=True, text=True)
    assert refused.returncode != 0 and "not finished" in refused.stderr
