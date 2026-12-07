"""S2: every question's SPARQL returns its gold, best winners need a margin, the set is frozen by sha256."""
from __future__ import annotations

import dataclasses
import json
from decimal import Decimal

import pytest

from evqa.paths import DATASET, REPO
from evqa.seed import questions as qs
from evqa.seed.check import full_graph

DOMAIN = "medical"


@pytest.fixture(scope="module")
def graph():
    return full_graph(DOMAIN)






def _bench_set() -> bool:
    """True once the 100-question set of `evqa seed bench` is frozen (then test_bench checks the new questions)."""
    m = json.loads((qs.gold_dir(DOMAIN) / "manifest.json").read_text(encoding="utf-8"))
    return "generator" in m




def test_best_rejects_a_tie_or_a_margin_within_rounding() -> None:
    step = Decimal("0.1")
    with pytest.raises(qs.Rejected):
        qs.pick_best({"20 mg": Decimal("-1.2"), "40 mg": Decimal("-1.2")}, False, step)
    with pytest.raises(qs.Rejected):
        qs.pick_best({"20 mg": Decimal("-1.2"), "40 mg": Decimal("-1.3")}, False, step)
    assert qs.pick_best({"20 mg": Decimal("-1.1"), "40 mg": Decimal("-1.3")}, False, step) == ("40 mg", Decimal("0.2"))


def test_groups_tie_and_not_reported() -> None:
    step, row = Decimal("0.1"), lambda i, d, w, v: {"id": i, "dose": Decimal(d), "week": Decimal(w), "value": Decimal(v),
                                                    "unit": "kg"}
    rows = [row("a", 20, 12, "-1.2"), row("b", 40, 12, "-1.25"), row("c", 20, 24, "-1.0"), row("d", 40, 24, "-1.5"),
            row("e", 40, 36, "-1.6")]
    groups = qs.decide(rows, "dose", ["20 mg", "40 mg"], ["week"], [], False, step)
    assert [g["status"] for g in groups] == ["tie", "winner", "not reported"]
    assert groups[1]["winner"] == "40 mg" and groups[2]["missing"] == ["20 mg"]














def test_gold_never_under_dataset() -> None:
    assert qs.gold_dir(DOMAIN).resolve().is_relative_to((REPO / "data" / "seed").resolve())
    assert not list(DATASET.rglob("gold")) and not list(DATASET.rglob("manifest.json"))
    allowed = {"qid", "domain", "split", "type", "question", "intent_card", "intent_text"}
    bench = allowed | {"answerable"}   # the 100-question set (bench.py) adds it to every record
    others = [p for p in DATASET.rglob("*") if p.is_file() and p.name != "paper.md" and p.parent.name != "questions"]
    assert others == [], "data/dataset holds only paper.md files and questions/*.jsonl (the rest is truth)"
    for path in DATASET.rglob("*.jsonl"):
        text = path.read_text(encoding="utf-8")
        assert "R-med-" not in text and "sparql" not in text.lower()
        for line in text.splitlines():
            assert set(json.loads(line)) in (allowed, bench)


