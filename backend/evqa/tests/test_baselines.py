"""Baseline runs (evqa/baselines): configs, the command, imported find hits, and the answer text evqa/scoring.py renders.
No model, no subprocess."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from pydantic import ValidationError

from repo_paths import REPO
from thesis_scorer import text as text_answer

from evqa import baselines, scoring
from evqa.contracts import Answer, AnswerRow, RunConfig

DOMAIN = "webis"
CONFIGS = REPO / "configs" / "evqa"


def _cfg(**kw) -> RunConfig:
    base = {"name": "practice-pqa-test", "domain": DOMAIN, "split": "practice", "system": "paperqa2-rag",
            "questions": ["p01", "p02", "p03"]}
    return RunConfig.model_validate({**base, **kw})


# ---------------------------------------------------------------- config
def test_evqa_config_dump_has_no_baseline_keys() -> None:
    """system/baseline are left out while None, so every existing run id stays the same."""
    dumped = RunConfig().model_dump(mode="json", exclude_none=True)
    assert "system" not in dumped and "baseline" not in dumped
    assert RunConfig.load(CONFIGS / "webis-practice-evqa.yaml").run_id() == "webis-practice-evqa-07edd6b43d"


def test_baseline_config_refuses_evqa_step_settings() -> None:
    assert _cfg().is_baseline()
    with pytest.raises(ValidationError):
        _cfg(closed_book=True)
    with pytest.raises(ValidationError):
        _cfg(steps={"spec": {"backend": "qwen", "model": "x"}})
    assert _cfg(llm={"backend": "claude", "model": "claude-haiku-5-5"}).is_baseline()   # via evqa.claude_gateway
    with pytest.raises(ValidationError):
        _cfg(llm={"backend": "openrouter", "model": "x"})
    with pytest.raises(ValidationError):
        RunConfig.model_validate({"baseline": {"settings": {}}})        # settings without a baseline system


@pytest.mark.parametrize("path", sorted(CONFIGS.glob("*-pqa-*.yaml")) + sorted(CONFIGS.glob("*-long-context.yaml")),
                         ids=lambda p: p.stem)
def test_baseline_configs_load(path: Path) -> None:
    cfg = RunConfig.load(path)
    assert cfg.is_baseline() and cfg.name == path.stem
    assert cfg.split == ("practice" if "practice" in cfg.name.split("-") else "test")


def test_command_passes_run_model_and_settings(tmp_path: Path) -> None:
    cfg = _cfg(baseline={"settings": {"evidence_k": 5}})
    cmd = baselines.command(cfg, tmp_path, tmp_path / "bl")
    s = json.loads(cmd[cmd.index("--settings") + 1])
    assert s == {"model": "orch-model", "think": False, "evidence_k": 5}
    assert cmd[cmd.index("--system") + 1] == "paperqa2-rag" and cmd[:4] == ["uv", "run", "--locked", "--project"]


# ---------------------------------------------------------------- import
def test_locate_and_find_hits() -> None:
    paper = "# T\n\nAlpha beta.\n\nGamma delta."
    assert baselines.locate("Gamma delta.", paper) == (18, 30)
    assert baselines.locate("", paper) == (0, len(paper))
    assert baselines.locate("\n Gamma delta.\n", paper) == (18, 30)
    assert baselines.locate("not here", paper) == (-1, -1)
    raw = {"system": "paperqa2-rag", "contexts": [
        {"paper": "P1", "text": "Alpha beta.", "summary": "s", "score": 5},
        {"paper": "P1", "text": "Alpha beta.", "summary": "again", "score": 4},
        {"paper": "P1", "text": "made up", "summary": "", "score": 1},
        {"paper": "P9", "text": "x", "summary": "", "score": 1}]}
    hits, missing = baselines.find_hits(raw, {"P1": paper})
    assert missing == 2 and len(hits) == 1 and hits[0].details["chunks"] == 3
    assert [(p.start, p.end) for p in hits[0].passages] == [(5, 16), (-1, -1)]


# ---------------------------------------------------------------- text score (rules: services/thesis-scorer tests)
def test_render_evqa_answer_states_values_and_papers() -> None:
    rows = [SimpleNamespace(paper="P-05")]
    ans = Answer(qid="Q", type="lookup", sentence="Two values.",
                 table=[AnswerRow(cells={"time point": "12 wk"}, value="-0.52", unit=text_answer.PP, rows=[0])])
    text = scoring.render(ans, rows)   # type: ignore[arg-type]
    assert text == "Two values.\n- time point 12 wk: -0.52 pp [P-05]"




def test_shipped_configs_are_named_like_their_files() -> None:
    for p in CONFIGS.glob("*.yaml"):
        data = yaml.safe_load(p.read_text())
        if data.get("system"):
            assert data["name"] == p.stem, p


def test_baseline_env_keeps_its_own_venv() -> None:
    env = baselines.baseline_env({"UV_PROJECT_ENVIRONMENT": "/tmp/u-thesis-venv", "VIRTUAL_ENV": "/x", "A": "1"})
    assert env == {"UV_PROJECT_ENVIRONMENT": "/tmp/u-thesis-venv-baselines", "A": "1"}
    assert baselines.baseline_env({"A": "1"}) == {"A": "1"}
