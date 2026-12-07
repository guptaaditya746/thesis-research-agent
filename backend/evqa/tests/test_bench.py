"""The 100-question generator (bench.py) and its rewording check (reword.py). No real LLM: fake models only.

Gold of every type is checked against a plain Python scan of the seed facts, so SPARQL and the scan must agree. The
tests read whatever seed.ttl holds (5 or 20 papers) and assert only what must hold for any seed.
"""
from __future__ import annotations

import json
import threading
import time
from decimal import Decimal
from pathlib import Path

import pytest

from evqa import llm
from evqa.seed import bench, reword
from evqa.seed import questions as qs

DOMAIN = "medical"


@pytest.fixture(scope="module")
def world() -> bench.World:
    return bench.World(DOMAIN)


@pytest.fixture(scope="module")
def valid(world):
    """Up to 6 valid candidates of each type."""
    rng = __import__("random").Random(1)
    cands = bench.candidates(world)
    out = {}
    for t in bench.TYPES:
        pool = bench.Pool(world, cands[t], rng, set())
        pool.fill(6)
        out[t] = pool.ok
    return out


def _match(f: dict, spec: qs.Spec, *, card: bool = True) -> bool:
    fx = spec.fixed
    if f["split"] != spec.split:
        return False
    if card and (f["stat"] != "MeanDifference" or f["comparator"] != (fx.get("comparator") or "placebo")):
        return False
    if fx.get("subject") and f["subject"] not in fx["subject"]:
        return False
    for slot in ("measure", "context"):
        if fx.get(slot) is not None and f[slot] != fx[slot]:
            return False
    for slot in ("dose", "week"):
        if fx.get(slot) is not None and f[slot] != Decimal(str(fx[slot])):
            return False
    return True


# ---------------------------------------------------------------- SPARQL -> gold, per type





def test_verdict_and_direction_rules() -> None:
    step = Decimal("0.1")
    assert bench._verdict(Decimal("-0.5"), False, step, "A", "B") == "A better"
    assert bench._verdict(Decimal("0.5"), False, step, "A", "B") == "B better"
    assert bench._verdict(Decimal("-0.1"), False, step, "A", "B") == "no clear difference"
    assert bench._direction([Decimal("-0.2"), Decimal("-0.5"), Decimal("-0.9")], step) == "goes down"
    assert bench._direction([Decimal("-0.5"), Decimal("-0.45")], step) == "flat"
    assert bench._direction([Decimal("-0.5"), Decimal("-0.9"), Decimal("-0.3")], step) == "mixed"
























# ---------------------------------------------------------------- choosing





# ---------------------------------------------------------------- rewording check

def _task() -> reword.Task:
    return reword.Task("Q", "How much does brenoxalin 20 mg change HbA1c at 24 weeks in elderly adults with type 2 "
                            "diabetes on metformin?",
                       [reword.Keep("name", "brenoxalin"), reword.Keep("dose", "20 mg"), reword.Keep("week", "24 weeks"),
                        reword.Keep("group", "elderly adults with type 2 diabetes on metformin"),
                        reword.Keep("measure", "HbA1c", ("ΔHbA1c", "glycated haemoglobin"))],
                       values=["-0.78"], other_names=["kavolemin", "atorvastatin"])


def test_check_accepts_a_faithful_rewording() -> None:
    ok = "In elderly adults with type 2 diabetes on metformin, what HbA1c change does brenoxalin 20 mg give at week 24?"
    assert reword.check(_task(), ok) == []


@pytest.mark.parametrize("text, problem", [
    ("How much does 20 mg change HbA1c at 24 weeks in elderly adults with type 2 diabetes on metformin?", "drops name"),
    ("How much does brenoxalin change HbA1c at 24 weeks in elderly adults with type 2 diabetes on metformin?",
     "drops dose"),
    ("How much does brenoxalin 20 mg change HbA1c at 24 weeks in adults with type 2 diabetes on metformin?",
     "drops group"),
    ("Does brenoxalin 20 mg lower HbA1c by 0.78 at 24 weeks in elderly adults with type 2 diabetes on metformin?",
     "leaks gold value"),
    ("How much does brenoxalin 20 mg change HbA1c at 24 or 52 weeks in elderly adults with type 2 diabetes on "
     "metformin?", "adds number"),
    ("How much does brenoxalin 20 mg change HbA1c at 24 weeks versus kavolemin in elderly adults with type 2 diabetes"
     " on metformin?", "adds drug"),
    ("Is it not reported how much brenoxalin 20 mg changes HbA1c at 24 weeks in elderly adults with type 2 diabetes"
     " on metformin?", "hints at the answer"),
    ("How much does brenoxalin 20 mg change weight at 24 weeks in elderly adults with type 2 diabetes on metformin?",
     "drops measure"),
])
def test_check_rejects(text: str, problem: str) -> None:
    assert any(p.startswith(problem) for p in reword.check(_task(), text)), reword.check(_task(), text)


class FakeGen:
    """Rewords by a script: a list of answers per template, used in turn; counts parallel calls."""
    model = "fake-gen"

    def __init__(self, script: dict[str, list[str]]):
        self.script, self.seen, self.lock, self.running, self.peak = script, {}, threading.Lock(), 0, 0

    def __call__(self, system: str, user: str, schema: dict) -> dict:
        with self.lock:
            self.running += 1
            self.peak = max(self.peak, self.running)
        time.sleep(0.02)
        tpl = json.loads(user)["template"]
        with self.lock:
            self.running -= 1
            i = self.seen.get(tpl, 0)
            self.seen[tpl] = i + 1
        answers = self.script.get(tpl, [tpl])
        return {"output": {"question": answers[min(i, len(answers) - 1)]}}


class FakeVer:
    model = "fake-ver"

    def __init__(self, same: bool = True):
        self.same, self.calls = same, 0

    def __call__(self, system: str, user: str, schema: dict) -> dict:
        self.calls += 1
        assert set(json.loads(user)) == {"original", "candidate"}   # blind: no generator reasons
        return {"output": {"same": self.same, "difference": None if self.same else "dose changed"}}


@pytest.fixture()
def no_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(llm, "CACHE", tmp_path)
    monkeypatch.setattr(llm, "LLM_LOG", tmp_path / "log.jsonl")


def test_reword_repairs_a_leak_then_passes(no_cache) -> None:
    t = _task()
    good = "For elderly adults with type 2 diabetes on metformin, how much does brenoxalin 20 mg move HbA1c at 24 weeks?"
    gen = FakeGen({t.template: [t.template.replace("change HbA1c", "lower HbA1c by 0.78"), good]})
    out = reword.reword_one(gen, FakeVer(), t)
    assert out["source"] == "llm" and out["text"] == good and len(out["attempts"]) == 2
    assert out["attempts"][0]["problems"] and out["attempts"][0]["verifier"] is None   # code check comes first


def test_reword_falls_back_to_template_when_verifier_disagrees(no_cache) -> None:
    t = _task()
    ver = FakeVer(same=False)
    out = reword.reword_one(FakeGen({}), ver, t)
    assert out["source"] == "template" and out["text"] == t.template
    assert len(out["attempts"]) == reword.ATTEMPTS and ver.calls == 1   # same pair again: from the call cache
    assert all(a["problems"][0].startswith("verifier") for a in out["attempts"])


def test_reword_all_runs_at_most_three_at_once(no_cache) -> None:
    tasks = [reword.Task(f"Q{i}", f"Which studies tested drug{i}x?", [reword.Keep("name", f"drug{i}x")])
             for i in range(9)]
    gen = FakeGen({})
    out = reword.reword_all(gen, FakeVer(), tasks)
    assert gen.peak <= 3 and set(out) == {t.qid for t in tasks}




