"""The cells of Extract's rows: one per question column, each with its own quote (docs/design/evqa-protocol.md).

    settings, failures = check_cells(drafts, columns, index)        code checks of the model's cells
    row.setting_set = cell_set(paper, settings)                     the row's cells as a SettingSet (Link and Answer)
    verify(rows, columns, source, lm, trace)                        separate blind verifier call, per paper
    work_out(rows, spec)                                            values given only as a difference

Code checks per cell: the column is a question column; "not stated" has no quote; else the quote is in paper.md
(anchor tolerance), the value is inside the quote (or made only of the quote's words, case and punctuation aside),
and every number of the value is in the quote. A failed cell
becomes "not stated" with the failed check as its note (the row stays).
Verifier: only the cells it does not support become "not stated"; the supported ones stay (the 8 Dec 2026 rule of
settings_v2: one rejected value must not wipe the others). An unreadable reply is asked once more; if it is still
unreadable, the code-checked cells stay and each gets the note "not verified".
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from decimal import Decimal
from typing import Any

import dspy

from evqa.answer import canon
from evqa.contracts import Dimension, Row, Setting, SettingSet, Spec, StdValue
from evqa.extract import anchor
from evqa.extract.prompt import CellDraft, CellVerdict, ReadResultCells, ResultCell, VerifyCells
from evqa.llm import service_failed

log = logging.getLogger(__name__)
NOT_STATED = "not stated"
VERIFY_BATCH = 40
SOURCE_CHARS = 12000


def within(part: str, whole: str) -> bool:
    """`part` occurs in `whole` after the anchor normalisation."""
    a, b = anchor.normalize(part), anchor.normalize(whole)
    return bool(a) and a.lower() in b.lower()


def _words_in(value: str, quote: str) -> bool:
    """Every word and number of `value` is in `quote` (case and punctuation aside): "RiverTask 2025" in "the
    RiverTask-2025 campaign". The value may be reordered or re-punctuated, never given new words."""
    want = re.findall(r"[a-z0-9]+", value.lower())
    have = set(re.findall(r"[a-z0-9]+", quote.lower()))
    return bool(want) and all(w in have for w in want)


def check_cells(drafts: list[CellDraft], columns: list[Dimension], index: anchor.Index
                ) -> tuple[list[Setting], list[str]]:
    """One Setting per column (in column order), code-checked (module doc)."""
    by: dict[str, CellDraft] = {}
    failures: list[str] = []
    keys = [c.key for c in columns]
    for d in drafts:
        if d.column not in keys:
            failures.append(f"unknown column {d.column!r}")
        elif d.column in by:
            failures.append(f"repeated column {d.column!r}")
        else:
            by[d.column] = d
    out: list[Setting] = []
    for c in columns:
        d = by.get(c.key)
        value = (d.value or "").strip() if d else ""
        quote = (d.quote or "").strip() if d else ""
        if d is None or not value or value.lower() == NOT_STATED:
            out.append(Setting(dimension=c.key, source="row"))
            continue
        error, span = "", None
        if not quote:
            error = "no quote"
        else:
            found = anchor.spans(index, quote)
            span = found[0] if found else None
            if span is None:
                error = "quote is not in the paper"
            elif not within(value, quote) and not _words_in(value, quote):
                error = "value is not copied from the quote"
            elif any(x not in quote.replace(",", "") for x in re.findall(r"\d+(?:\.\d+)?", value.replace(",", ""))):
                error = "a number of the value is not in the quote"
        if error:
            failures.append(f"{c.key}: {error}")
            out.append(Setting(dimension=c.key, source="row", note=error))
        else:
            out.append(Setting(dimension=c.key, value=value, quote=quote, source="row", start=span[0], end=span[1]))
    return out, failures


def cell_set(paper: str, settings: list[Setting], columns: list[Dimension]) -> SettingSet:
    """The row's cells as a SettingSet. Rows of one paper whose setting cells mean the same (canonical values) share
    the id, so Link judges each combination once."""
    kinds = {c.key: c for c in columns}
    sig = [(s.dimension, canon.value(kinds[s.dimension].type, s.value) if s.dimension in kinds else s.value)
           for s in settings if s.dimension in kinds and kinds[s.dimension].kind == "setting"]
    digest = hashlib.sha256(json.dumps(sig).encode()).hexdigest()[:8]
    label = " · ".join(s.value for s in settings if s.value != NOT_STATED) or NOT_STATED
    return SettingSet(id=f"{paper}/cells-{digest}", paper=paper, settings=settings, label=label)


def refresh(row: Row, columns: list[Dimension]) -> None:
    """Rebuild the row's set id and label after its cells changed."""
    if row.setting_set is not None:
        row.setting_set = cell_set(row.paper, row.setting_set.settings, columns)
        row.settings = row.setting_set.id


# ---------------------------------------------------------------- result columns
def read_results(rows: list[Row], columns: list[Dimension], source: str, index: anchor.Index, lm: dspy.BaseLM,
                 trace: list[dict[str, Any]] | None = None) -> None:
    """Fill the result columns (kind "result") of one paper's rows from all its passages (ReadResultCells), code
    checked like any cell (row id, column, quote in the paper, value inside the quote). The verifier checks them
    afterwards with the other cells."""
    asked = [c for c in columns if c.kind == "result"]
    mine = [r for r in rows if not r.dropped and r.setting_set is not None]
    if not asked or not mine:
        return
    shown = [{"id": str(i + 1), "subject": r.subject, "quote": r.quote,
              "cells": {s.dimension: s.value for s in r.setting_set.settings if s.value != NOT_STATED}}
             for i, r in enumerate(mine)]
    step: dict[str, Any] = {"read_results": True, "cells": None, "failures": [], "error": ""}
    try:
        with dspy.context(lm=lm, adapter=dspy.JSONAdapter()):
            out = dspy.Predict(ReadResultCells)(columns=json.dumps([{"key": c.key, "question": c.question}
                                                                     for c in asked]),
                                                results=json.dumps(shown, ensure_ascii=False),
                                                source=source[:SOURCE_CHARS])
        got = [c if isinstance(c, ResultCell) else ResultCell.model_validate(c) for c in out.cells or []]
    except Exception as exc:   # noqa: BLE001 - an unreadable reply: the result columns stay "not stated"
        if service_failed(exc):
            raise
        step["error"] = f"{type(exc).__name__}: {exc}"[:300]
        if trace is not None:
            trace.append(step)
        return
    step["cells"] = [c.model_dump() for c in got]
    keys = {c.key for c in asked}
    for c in got:
        try:
            row = mine[int(c.row) - 1]
        except (ValueError, IndexError):
            step["failures"].append(f"row {c.row!r} is not a listed result")
            continue
        if c.column not in keys:
            step["failures"].append(f"column {c.column!r} is not a result column")
            continue
        settings, fails = check_cells([CellDraft(column=c.column, value=c.value, quote=c.quote)],
                                      [d for d in asked if d.key == c.column], index)
        if fails or settings[0].value == NOT_STATED:
            step["failures"] += fails
            continue
        row.setting_set.settings = [settings[0] if s.dimension == c.column else s for s in row.setting_set.settings]
    if trace is not None:
        trace.append(step)


# ---------------------------------------------------------------- verifier
def verify(rows: list[Row], columns: list[Dimension], source: str, lm: dspy.BaseLM,
           trace: list[dict[str, Any]] | None = None) -> None:
    """Blind check of every stated cell of `rows` (one paper) against `source` (module doc)."""
    cands: dict[str, tuple[str, str, str, str, str]] = {}
    where: dict[tuple[str, str, str, str, str], list[tuple[Row, Setting]]] = {}
    for row in rows:
        if row.dropped or row.setting_set is None:
            continue
        for s in row.setting_set.settings:
            if s.value == NOT_STATED:
                continue
            k = (row.quote, row.raw, s.dimension, s.value, s.quote)
            if k not in where:
                cands[str(len(cands) + 1)] = k
            where.setdefault(k, []).append((row, s))
    if not cands:
        return
    ids = list(cands)
    verdicts: dict[str, bool] = {}
    for start in range(0, len(ids), VERIFY_BATCH):
        part = ids[start:start + VERIFY_BATCH]
        shown = json.dumps([{"id": i, "result": cands[i][0], "number": cands[i][1], "column": cands[i][2],
                             "value": cands[i][3], "quote": cands[i][4]} for i in part], ensure_ascii=False)
        step: dict[str, Any] = {"candidates": json.loads(shown), "verdicts": None, "error": ""}
        got = None
        for attempt in range(2):
            try:
                with dspy.context(lm=lm, adapter=dspy.JSONAdapter()):
                    out = dspy.Predict(VerifyCells)(source=source[:SOURCE_CHARS], candidates=shown,
                                                    config={"attempt": attempt} if attempt else {})
                vs = [v if isinstance(v, CellVerdict) else CellVerdict.model_validate(v) for v in out.verdicts or []]
                by = {v.id: v.supported for v in vs}
                if set(by) != set(part):
                    raise ValueError(f"verdict ids {sorted(by)} do not match the candidates {part}")
                got = by
                step["verdicts"] = [v.model_dump() for v in vs]
                break
            except Exception as exc:   # noqa: BLE001 - an unreadable reply is asked once more
                if service_failed(exc):
                    raise
                step["error"] = f"{type(exc).__name__}: {exc}"[:300]
        if trace is not None:
            trace.append(step)
        if got is None:
            for i in part:
                for _, s in where[cands[i]]:
                    s.note = "not verified (verifier reply unreadable)"
            continue
        verdicts.update(got)
    for i, ok in verdicts.items():
        if ok:
            continue
        for _, s in where[cands[i]]:
            s.note = f"verifier did not support {s.value!r}"
            s.value, s.quote, s.start, s.end = NOT_STATED, "", None, None
    for row in rows:
        refresh(row, columns)


# ---------------------------------------------------------------- values given as a difference
def _same_cells(a: Row, b: Row, columns: list[Dimension]) -> bool:
    """Every setting column both rows state means the same (code canonical forms)."""
    if a.setting_set is None or b.setting_set is None:
        return True
    va = {s.dimension: s.value for s in a.setting_set.settings}
    vb = {s.dimension: s.value for s in b.setting_set.settings}
    for c in columns:
        if c.kind != "setting":
            continue
        x, y = va.get(c.key, NOT_STATED), vb.get(c.key, NOT_STATED)
        if NOT_STATED in (x, y):
            continue
        if canon.same(c.type, x, y) is not True and canon.value(c.type, x) != canon.value(c.type, y):
            return False
    return True


def _names(label: str, spec: Spec) -> list[str]:
    for n in spec.subjects:
        if n.label.lower() == label.lower() or label.lower() in (s.lower() for s in n.synonyms):
            return [n.label, *n.synonyms]
    return [label]


def work_out(rows: list[Row], spec: Spec, columns: list[Dimension], sign_of: dict[int, str]) -> None:
    """Rows whose number is a difference to another subject's value (row.relative_to): the value is the other
    subject's value in the same paper with the same setting cells, plus or minus the difference (`sign_of[id(row)]`
    is "+" or "-"). Cells the row leaves "not stated" take the base row's cells. No single base value: the row keeps
    no value (std None) and says why in its note."""
    def bases_of(row: Row, subject: str) -> list[Row]:
        names = {n.lower() for n in _names(subject, spec)}
        return [b for b in rows if b is not row and not b.relative_to and not b.dropped and b.quote_ok
                and b.std is not None and b.std.value and b.paper == row.paper
                and (b.subject.lower() in names or any(n in b.subject.lower() for n in names))
                and _same_cells(row, b, columns)]

    for row in rows:
        if not row.relative_to or row.dropped or row.std is None:
            continue
        bases = bases_of(row, row.relative_to)
        sign = sign_of.get(id(row), "")
        own = bases_of(row, row.subject) if not bases else []
        if not bases and len({Decimal(b.std.value) for b in own}) == 1 and sign in ("+", "-"):
            # "A is higher than B by d" written as A's row: A's own value is known, so the row states B's value
            # (B = A - d when A is above, A + d when below)
            row.subject, row.relative_to = row.relative_to, row.subject
            sign = "-" if sign == "+" else "+"
            bases = own
            row.note = "; ".join(x for x in [row.note, "difference read the other way round: the row is for "
                                                         f"{row.subject}"] if x)
        values = {Decimal(b.std.value) for b in bases}
        if len(values) != 1 or sign not in ("+", "-"):
            why = "no value of" if not values else "more than one value of" if len(values) > 1 else "no direction for"
            row.note = "; ".join(x for x in [row.note, f"given as a difference to {row.relative_to}: {why} "
                                                         f"{row.relative_to} with the same cells"] if x)
            row.std = None
            continue
        base = bases[0]
        diff = abs(Decimal(row.std.value)) if row.std.value else None
        if diff is None:
            row.std = None
            continue
        got = Decimal(base.std.value) + (diff if sign == "+" else -diff)
        decimals = max(base.std.decimals, row.std.decimals)
        row.std = StdValue(value=str(got.quantize(Decimal(1).scaleb(-decimals))), unit=base.std.unit,
                           decimals=decimals, sign_basis=base.std.sign_basis)
        row.note = "; ".join(x for x in [row.note, f"worked out: {base.subject} {base.std.value} {sign} {diff} "
                                                     f"(difference given in the quote)"] if x)
        if row.setting_set is not None and base.setting_set is not None:
            mine = {s.dimension: s for s in row.setting_set.settings}
            for s in base.setting_set.settings:
                if mine.get(s.dimension) is None or mine[s.dimension].value == NOT_STATED:
                    mine[s.dimension] = s.model_copy()
            row.setting_set = row.setting_set.model_copy(
                update={"settings": [mine[c.key] for c in columns if c.key in mine]})
            refresh(row, columns)
