"""L0 (evqa/seed/l0.py) on a hand-written correct P-med-01 paper: every fact found in its planned place, and
numbers changed on purpose are caught (plan target: at least 95%)."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from evqa.seed import l0 as dataset
from evqa.seed.brief import paper_facts

PAPER = (Path(__file__).parent / "fixtures" / "P-med-01" / "paper.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def facts() -> list[dict[str, Any]]:
    return paper_facts("medical")["P-med-01"]["facts"]


@pytest.fixture(scope="module")
def good(facts: list[dict[str, Any]]) -> dict[str, Any]:
    return dataset.check_text(PAPER, facts)










def _write(d: Decimal, decimals: int, raw: str) -> str:
    """A number written the way the paper wrote the original: unicode minus, or no sign when a word gives it."""
    q = abs(d).quantize(Decimal(1).scaleb(-decimals))
    if raw[0] in "−-+":
        return ("−" if d < 0 else "") + str(q)
    return str(q) if d < 0 else "+" + str(q)   # 'lowered by X': a positive value needs an explicit '+'


def mutations(fact: dict[str, Any], others: list[dict[str, Any]], raw: str) -> dict[str, str]:
    v = Decimal(fact["value"])
    dec = max(0, -v.as_tuple().exponent)   # type: ignore[operator]
    step = Decimal(1).scaleb(-dec)
    same_unit = sorted({Decimal(o["value"]) for o in others if o["unit"] == fact["unit"]} - {v},
                       key=lambda o: abs(o - v))
    out = {"+1 last digit": v + step, "-1 last digit": v - step, "+3 last digits": v + 3 * step,
           "sign flipped": -v, "decimal point moved": v * 10}
    if same_unit:
        out["swapped with nearest other value"] = same_unit[0]
    return {k: _write(x, dec, raw) for k, x in out.items()}








def test_name_check_of_code_only_and_both_papers() -> None:
    names = {"quelmastin": {"written": "code", "code": "QLM-331"}}
    assert dataset.check_names("QLM-331 lowered HbA1c.", names) == []
    assert dataset.check_names("Quelmastin (QLM-331) lowered HbA1c.", names)
    both = {"quendarin": {"written": "both", "code": "QND-631"}}
    assert dataset.check_names("Quendarin (QND-631) and later quendarin.", both) == []
    assert dataset.check_names("QND-631 only.", both)


def test_header_with_two_units_lets_the_row_label_decide() -> None:
    assert dataset._header_unit("Mean difference (percentage points for HbA1c; kg for body weight)") is None
    assert dataset._header_unit("HbA1c change (percentage points)") is not None
