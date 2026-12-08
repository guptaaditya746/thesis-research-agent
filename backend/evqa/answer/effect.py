"""Answer for effect questions: does one option change the measure compared with another? Code only.

Two forms (Spec.by):
- by "" (two subjects, A = spec.subjects[0], B = spec.subjects[1]; or one subject and the comparator):
  head_to_head      a row of A whose comparator names B: difference = its value; a row of B vs A: minus its value.
  same_comparator   rows of A and of B against the same other comparator C with the same open cells: each side
                    counts with its best value; one entry per (C, cells) where both sides have a row.
  same_settings     rows of A and of B with no comparator and the same open setting cells: difference A - B.
  vs_comparator     one subject and the comparator named only in its rows: the row of A as reported.
- by a column (one subject under two settings, "does fine-tuning change X?"):
  by_column         two rows of A whose cells are the same in every open setting column except `by` and differ in
                    `by`: difference = later - earlier, where earlier is the value the paper reports first (the
                    reference usually comes first); both values and labels are given, so the direction reads either
                    way.
Each entry also carries the result columns (kind "result", e.g. a test outcome) the two rows state.
Verdict: |difference| <= the rounding step of the printed values -> "no clear difference"; else which side is
higher, and "better" by spec.higher_is_better when it is known. No entry -> not_reported (the sentence names the
side with no row).
"""
from __future__ import annotations

import re
from decimal import Decimal

from evqa.answer import canon
from evqa.answer.core import (NOT_REPORTED, NOT_STATED, SUBJECT, _common_unit, _fmt, _group_cells, _view, cell,
                              describe, fits, label, number, shown_columns, step_of, table, with_conflicts)
from evqa.contracts import Answer, EffectEntry, Name, Row, Spec

NO_CLEAR = "no clear difference"


def _words(text: str | None) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower())) - {"the", "a", "vs", "versus"}


def names_it(text: str | None, name: Name) -> bool:
    """The row's comparator text names `name` (its label or a synonym: all the name's words are in the text)."""
    got = _words(text)
    return bool(got) and any((w := _words(alias)) and w <= got for alias in (name.label, *name.synonyms))


def verdict(diff: Decimal, step: Decimal, a: str, b: str, hib: bool | None) -> str:
    if abs(diff) <= step:
        return NO_CLEAR
    if hib is None:
        return f"{a} higher" if diff > 0 else f"{b} higher"
    return f"{a} better" if (diff > 0) == hib else f"{b} better"


def _setting_cols(spec: Spec, skip: str = "") -> list[str]:
    return [c for c in shown_columns(spec) if c != skip and _view().cols.get(c) is not None
            and _view().cols[c].kind == "setting"]


def _result_cols(spec: Spec) -> list[str]:
    return [d.key for d in spec.dimensions if d.kind == "result"]


def _results(rows: list[Row], spec: Spec) -> dict[str, str]:
    out: dict[str, str] = {}
    for k in _result_cols(spec):
        said = [cell(r, k) for r in rows if cell(r, k) != NOT_STATED]
        if said:
            out[k] = said[0]
    return out


def effect(spec: Spec, rows: list[Row]) -> Answer:
    a_name = spec.subjects[0]
    a = a_name.label
    used = [(i, r) for i, r in enumerate(rows) if fits(r, spec, index=i)]
    open_cols = _setting_cols(spec, skip=spec.by)
    cols = [SUBJECT, *([spec.by] if spec.by else []), "comparator", *open_cols, *_result_cols(spec)]
    ans = Answer(qid=spec.qid, type="effect", columns=[label(c) for c in cols])
    hib = spec.higher_is_better
    if used:
        ans.table = table(used, [c for c in cols if c != "comparator"],
                          extra={i: {"comparator": r.comparator or NOT_STATED} for i, r in used})
    if spec.by:
        entries, b = _by_column(spec, used, a, open_cols, hib), f"{a} under another {spec.by.replace('_', ' ')}"
    elif len(spec.subjects) > 1:
        b_name = spec.subjects[1]
        entries, b = _two_subjects(spec, used, a_name, b_name, open_cols, hib), b_name.label
    else:
        b = spec.comparator.label if spec.comparator else "the comparator"
        entries = []
        for i, r in used:
            if r.subject.lower() != a.lower():
                continue
            v, step = number(r), step_of([r.std.decimals])
            rb = spec.comparator.label if spec.comparator else (r.comparator or "the comparator")
            entries.append(EffectEntry(basis="vs_comparator", group={**_cells(r, open_cols), "paper": r.paper},
                                       a=a, b=rb, difference=str(v), unit=r.std.unit, step=str(step),
                                       verdict=verdict(v, step, a, rb, hib), papers=[r.paper], rows=[i],
                                       result=_results([r], spec)))
    ans.effects = entries
    if not entries:
        ans.not_reported = True
        sides = {r.subject.lower() for _, r in used}
        missing = [n.label for n in spec.subjects[:2] if n.label.lower() not in sides]
        if missing and not spec.by:
            ans.sentence = f"{NOT_REPORTED[:-1]} for {' and '.join(missing)}: no difference between {a} and {b}."
        elif used:
            ans.sentence = (f"{NOT_REPORTED[:-1]}: no two values of {a} and {b} were reported under the same "
                            "settings.")
        else:
            ans.sentence = NOT_REPORTED
        return with_conflicts(ans, used)
    parts = []
    for e in entries:
        where = describe({k: v for k, v in e.group.items() if k != "paper"}) or "all"
        how = {"head_to_head": "head to head", "same_comparator": f"both vs {e.group.get('comparator', '')}",
               "same_settings": "same settings", "by_column": "", "vs_comparator": ""}[e.basis]
        values = f"{e.a} {_fmt(e.a_value, e.unit)} vs {e.b} {_fmt(e.b_value, e.unit)}; " if e.a_value else ""
        res = "; " + describe(e.result) if e.result else ""
        parts.append(f"{where}: {e.verdict} ({values}{e.a} - {e.b} = {_fmt(e.difference, e.unit)}"
                     f"{', ' + how if how else ''}{res}) [{', '.join(e.papers)}]")
    ans.sentence = f"{spec.measure.label}: " + "; ".join(parts) + "."
    return with_conflicts(ans, used)


def _cells(r: Row, open_cols: list[str]) -> dict[str, str]:
    return {c: cell(r, c) for c in open_cols}


def _by_column(spec: Spec, used: list[tuple[int, Row]], a: str, open_cols: list[str], hib: bool | None
               ) -> list[EffectEntry]:
    """Pairs of rows of A that differ only in column Spec.by (module doc)."""
    by = spec.by
    mine = [(i, r) for i, r in used if r.subject.lower() == a.lower() and cell(r, by) != NOT_STATED]
    by_cells = _group_cells(mine, by)
    other = {c: _group_cells(mine, c) for c in open_cols}
    groups: dict[tuple[str, ...], list[tuple[int, Row]]] = {}
    for i, r in mine:
        groups.setdefault(tuple(other[c][i] for c in open_cols), []).append((i, r))
    entries: list[EffectEntry] = []
    for key, grp in groups.items():
        def first_seen(v: str) -> tuple[int, int]:   # where the paper reports the value first, then row order
            return min((r.quote_start if r.quote_start >= 0 else 10**9, n) for n, (i, r) in enumerate(grp)
                       if by_cells[i] == v)
        values = sorted({by_cells[i] for i, _ in grp}, key=first_seen)
        if len(values) < 2:
            continue
        unit, vals = _common_unit(grp)
        first = {v: next(i for i, _ in grp if by_cells[i] == v and i in vals) for v in values
                 if any(by_cells[i] == v and i in vals for i, _ in grp)}
        ref = values[0]
        if ref not in first:
            continue
        byi = dict(grp)
        for v in values[1:]:
            if v not in first:
                continue
            ia, ib = first[v], first[ref]
            diff = vals[ia] - vals[ib]
            step = step_of([byi[ia].std.decimals, byi[ib].std.decimals])
            la, lb = f"{a} ({v})", f"{a} ({ref})"
            entries.append(EffectEntry(basis="by_column", group={**dict(zip(open_cols, key, strict=True)),
                                                                 "paper": ", ".join(sorted({byi[ia].paper,
                                                                                            byi[ib].paper}))},
                                       a=la, b=lb, a_value=str(vals[ia]), b_value=str(vals[ib]),
                                       difference=str(diff), unit=unit, step=str(step),
                                       verdict=verdict(diff, step, la, lb, hib),
                                       papers=sorted({byi[ia].paper, byi[ib].paper}), rows=[ia, ib],
                                       result=_results([byi[ia], byi[ib]], spec)))
    return entries


def _two_subjects(spec: Spec, used: list[tuple[int, Row]], a_name: Name, b_name: Name, open_cols: list[str],
                  hib: bool | None) -> list[EffectEntry]:
    a, b = a_name.label, b_name.label
    entries: list[EffectEntry] = []
    indirect: list[tuple[int, Row]] = []
    for i, r in used:
        is_a, is_b = r.subject.lower() == a.lower(), r.subject.lower() == b.lower()
        if is_a and names_it(r.comparator, b_name):
            sign = Decimal(1)
        elif is_b and names_it(r.comparator, a_name):
            sign = Decimal(-1)
        else:
            if is_a or is_b:
                indirect.append((i, r))
            continue
        v, step = sign * number(r), step_of([r.std.decimals])
        entries.append(EffectEntry(basis="head_to_head", group={**_cells(r, open_cols), "paper": r.paper}, a=a, b=b,
                                   difference=str(v), unit=r.std.unit, step=str(step),
                                   verdict=verdict(v, step, a, b, hib), papers=[r.paper], rows=[i],
                                   result=_results([r], spec)))
    if entries:
        return entries
    group_cells = {c: _group_cells(indirect, c) for c in open_cols}
    groups: dict[tuple[str, ...], list[tuple[int, Row]]] = {}
    for i, r in indirect:
        key = (canon.plain(r.comparator or "") or NOT_STATED, *(group_cells[c][i] for c in open_cols))
        groups.setdefault(key, []).append((i, r))
    for key in sorted(groups, key=lambda k: (k[0], *(canon.sort_key(_view().cols[c].type, v)
                                                     for c, v in zip(open_cols, k[1:], strict=True)))):
        grp = groups[key]
        unit, vals = _common_unit(grp)
        side: dict[str, int] = {}
        for i, r in grp:
            if i not in vals:
                continue
            s = r.subject.lower()
            if s not in side or ((vals[i] > vals[side[s]]) if (hib is None or hib) else vals[i] < vals[side[s]]):
                side[s] = i
        if a.lower() not in side or b.lower() not in side:
            continue
        ia, ib = side[a.lower()], side[b.lower()]
        by = dict(grp)
        diff = vals[ia] - vals[ib]
        step = step_of([by[ia].std.decimals, by[ib].std.decimals])
        comp = by[ia].comparator
        basis = "same_comparator" if comp else "same_settings"
        entries.append(EffectEntry(basis=basis,
                                   group={**({"comparator": comp} if comp else {}),
                                          **dict(zip(open_cols, key[1:], strict=True))},
                                   a=a, b=b, a_value=str(vals[ia]), b_value=str(vals[ib]), difference=str(diff),
                                   unit=unit, step=str(step), verdict=verdict(diff, step, a, b, hib),
                                   papers=sorted({by[ia].paper, by[ib].paper}), rows=[ia, ib],
                                   result=_results([by[ia], by[ib]], spec)))
    return entries
