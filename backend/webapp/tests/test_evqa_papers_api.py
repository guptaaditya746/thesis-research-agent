"""/api/evqa/papers: serves the dataset's paper.md files and nothing else (never the seed, where the gold lives)."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from evqa import paths
from webapp.evqa_papers_api import router


@pytest.fixture
def data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    dataset, seed = tmp_path / "dataset", tmp_path / "seed"
    for pid, title in (("P1", "First paper"), ("P10", "Tenth paper"), ("P2", "Second paper")):
        (dataset / "webis" / pid).mkdir(parents=True)
        (dataset / "webis" / pid / "paper.md").write_text(f"# {title}\n\nnDCG@10 = 0.42\n", encoding="utf-8")
    (dataset / "webis" / "P3").mkdir()                         # no paper.md: not listed
    (seed / "webis" / "P1").mkdir(parents=True)
    (seed / "webis" / "gold.json").write_text('{"secret": true}', encoding="utf-8")
    (seed / "webis" / "P1" / "paper.md").write_text("# gold copy\n", encoding="utf-8")
    (dataset / "webis" / "P9").symlink_to(seed / "webis" / "P1")      # a link into the seed is refused too
    monkeypatch.setattr(paths, "DATASET", dataset)
    monkeypatch.setattr(paths, "SEED", seed)
    return tmp_path


def client() -> TestClient:
    app = FastAPI()
    app.include_router(router, prefix="/api")
    return TestClient(app)


def test_lists_and_serves_paper_md(data: Path) -> None:
    c = client()
    assert c.get("/api/evqa/papers/webis").json() == [
        {"id": "P1", "title": "First paper"}, {"id": "P2", "title": "Second paper"},
        {"id": "P10", "title": "Tenth paper"}]
    p = c.get("/api/evqa/papers/webis/P10").json()
    assert p == {"id": "P10", "title": "Tenth paper", "text": "# Tenth paper\n\nnDCG@10 = 0.42\n"}


def test_refuses_traversal_and_gold(data: Path) -> None:
    c = client()
    for bad in ("P3", "P9", "nope", "..", "...", "%2E%2E", "..%2F..%2Fseed%2Fwebis%2Fgold.json",
                "P1%2F..%2F..%2F..%2Fseed%2Fwebis%2FP1", "gold.json", ".hidden"):
        r = c.get(f"/api/evqa/papers/webis/{bad}")
        assert r.status_code == 404, bad
        assert "secret" not in r.text and "gold copy" not in r.text, bad
    for bad_domain in ("..", "%2E%2E", "seed", "webis%2F..%2F..%2Fseed"):
        assert c.get(f"/api/evqa/papers/{bad_domain}").status_code == 404, bad_domain
        assert c.get(f"/api/evqa/papers/{bad_domain}/P1").status_code == 404, bad_domain
    assert c.get("/api/evqa/papers/../seed/webis/P1").status_code == 404
