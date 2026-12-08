"""Canonical forms of cell values by column type, so values that say the same thing in other words group together.
No LLM, no word lists: a column's type (contracts.ColumnType) decides how its values are read.

    amount("24 weeks") == amount("week 24") == Amount(24, "week")      the one number of a text and the word next to it
    amount("50,000") == amount("50k") == Amount(50000, "")
    value("ordered", "Week 24") == value("ordered", "24 weeks")         canonical text (for keys and table cells)
    same(type, a, b) -> True | False | None                             None: code cannot decide (the model links it)
    sort_key(type, text)                                                 amounts by size (units converted), names by letters

Used by Extract (merge key), Link (code verdicts) and Answer (fit, columns, groups). Text that does not parse stays as
written (lower-cased, spaces collapsed), so nothing is silently merged.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from evqa import norm

NOT_STATED = "not stated"
_NUM = re.compile(r"(?<![\w.])[-−]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\d,])|(?<![\w.])[-−]?\d+(?:\.\d+)?(?:\s?[kKmM](?![a-zA-Z]))?")
_WORD = re.compile(r"[A-Za-zµ%]+")
_SCALE = {"k": Decimal(1000), "m": Decimal(1000000)}


@dataclass(frozen=True)
class Amount:
    number: Decimal
    unit: str          # a unit norm.py knows (its IRI), "" when none


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower()).strip(" .,;:()")



def numbers(text: str) -> list[Decimal]:
    """Every number written in `text` ("50,000" and "50k" are 50000)."""
    out = []
    for m in _NUM.finditer(text or ""):
        raw = m.group(0).replace("−", "-").replace(",", "").replace(" ", "")
        scale = Decimal(1)
        if raw[-1:].lower() in _SCALE:
            scale, raw = _SCALE[raw[-1].lower()], raw[:-1]
        try:
            out.append(Decimal(raw) * scale)
        except InvalidOperation:
            continue
    return out


def amount(text: str) -> Amount | None:
    """The single amount of `text`: exactly one number, with the unit norm.py reads next to it (after it, or a unit
    word right before it: "week 24"). Other words next to the number are not a unit (within one column they name the
    same kind of thing: "top 100" = "depth 100"). None when the text holds no number or more than one."""
    text = text or ""
    found = list(_NUM.finditer(text))
    nums = numbers(text)
    if len(found) != 1 or len(nums) != 1:
        return None
    m = found[0]
    unit = ""
    for f in norm.find_values(text):
        if f.value.unit and f.value.value is not None and abs(f.value.value) == abs(nums[0]):
            unit = f.value.unit
            break
    if not unit:
        before = list(_WORD.finditer(text[:m.start()]))
        if before and not text[before[-1].end():m.start()].strip(" -:"):
            unit = norm.unit_of_word(before[-1].group(0)) or ""
    return Amount(nums[0], unit)


def _base(a: Amount) -> tuple[Decimal, str]:
    """The amount in its dimension's base unit when norm.py knows the unit, else as written."""
    info = norm.units().get(a.unit)
    if info and info.get("multiplier"):
        return (a.number * Decimal(str(info["multiplier"]))).normalize(), str(info.get("dimension", a.unit))
    return a.number, a.unit


def value(kind: str, text: str | None) -> str:
    """The canonical text of a cell value of a column of type `kind`."""
    if text is None or not str(text).strip() or plain(str(text)) == NOT_STATED:
        return ""
    a = amount(str(text))
    if a is not None and (kind in ("number", "ordered") or a.unit):   # a name cell holding a measured amount
        n, u = _base(a)                                              # ("50 mg daily") reads as that amount
        return f"{format(n.normalize(), 'f')} {u}".strip()
    return re.sub(r"[^a-z0-9%@.+]+", " ", plain(str(text))).strip()


def same(kind: str, a: str | None, b: str | None) -> bool | None:
    """Do two cell values mean the same? True/False when code can tell, None when it cannot (the model links them).
    Amounts: same number (units converted when both are known; a unit word on one side only is not a difference).
    Names: the same canonical text is the same; anything else is for the model."""
    va, vb = value(kind, a), value(kind, b)
    if not va or not vb:
        return None
    if va == vb:
        return True
    if kind in ("number", "ordered"):
        x, y = amount(str(a)), amount(str(b))
        if x is None or y is None:
            return None
        (nx, ux), (ny, uy) = _base(x), _base(y)
        if ux and uy and ux != uy:
            return None                       # different kinds of unit: not comparable by code
        if not (ux and uy) and x.number != y.number:
            return False
        return nx == ny if (ux and uy) else True
    return None


def sort_key(kind: str, text: str) -> tuple:
    """Amounts by size (units converted), then other text by letters; "not stated" last."""
    if not text or plain(text) == NOT_STATED:
        return (2, Decimal(0), "")
    if kind in ("number", "ordered"):
        a = amount(text)
        if a is not None:
            n, u = _base(a)
            return (0, n, u)
    return (1, Decimal(0), plain(text))
