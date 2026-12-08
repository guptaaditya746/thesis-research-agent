"""Answer for trend questions (the measure as an ordered amount grows): ordered rows and a direction per group. Code only.

Axis = spec.by (an ordered column; Spec keeps it open). The other open setting columns (and the subject when there
are several) split the rows into groups; in each group the points are ordered by the axis (canon.sort_key: amounts by
size, units converted: '12 weeks' < '24 weeks' < '12 months', '1,000' < '50k'). Values at one axis point within the rounding step merge into one
point (all their rows kept); values further apart make the group's direction "unclear" (they are also listed in
Answer.conflicts when they come from different papers). Rows with no stated axis value are left out of the series.

Direction from consecutive points: a step above the rounding step (one unit of the last printed decimal of the
less precise value) goes up, below minus the step goes down, else flat.
  all flat -> "flat"; only down (and flat) -> "decreasing"; only up (and flat) -> "increasing"; both -> "mixed";
  one point -> "one point".
"""
from __future__ import annotations

from decimal import Decimal

from evqa.answer import canon
from evqa.answer.core import (NOT_REPORTED, NOT_STATED, SUBJECT, _common_unit, _fmt, _group_cells, _view, describe,
                              fits, kind_of, label, shown_columns, step_of, table, with_conflicts)
from evqa.contracts import Answer, Row, Spec, TrendSeries


def direction(values: list[Decimal], steps: list[Decimal]) -> str:
    """Direction of an ordered series; steps[k] is the rounding step between values k and k+1."""
    if len(values) < 2:
        return "one point"
    moves = {"down" if y - x < -s else "up" if y - x > s else "flat"
             for x, y, s in zip(values, values[1:], steps, strict=False)}
    moves.discard("flat")
    if not moves:
        return "flat"
    return "mixed" if len(moves) > 1 else {"down": "decreasing", "up": "increasing"}[moves.pop()]


def trend(spec: Spec, rows: list[Row]) -> Answer:
    axis = spec.by
    cols = [c for c in shown_columns(spec) if c == axis or (_view().cols.get(c) and _view().cols[c].kind == "setting")]
    if axis not in cols:
        cols.append(axis)
    if len(spec.subjects) != 1 and SUBJECT not in cols:
        cols = [SUBJECT, *cols]
    axis_col = axis
    by_cols = [c for c in cols if c != axis_col]
    used = [(i, r) for i, r in enumerate(rows) if fits(r, spec, index=i)]
    ans = Answer(qid=spec.qid, type="trend", columns=[label(c) for c in cols])
    if not used:
        ans.not_reported, ans.sentence = True, NOT_REPORTED
        return ans
    ans.table = table(used, cols)
    cells = {c: _group_cells(used, c) for c in cols}
    groups: dict[tuple[str, ...], list[tuple[int, Row]]] = {}
    for i, r in used:
        if cells[axis_col][i] != NOT_STATED:
            groups.setdefault(tuple(cells[c][i] for c in by_cols), []).append((i, r))
    order = sorted(groups, key=lambda g: tuple(canon.sort_key(kind_of(c), v)
                                               for c, v in zip(by_cols, g, strict=True)))
    for g in order:
        grp = groups[g]
        unit, vals = _common_unit(grp)
        at: dict[str, list[tuple[int, Row]]] = {}
        for i, r in grp:
            if i in vals:
                at.setdefault(cells[axis_col][i], []).append((i, r))
        points, values, decimals, unclear = [], [], [], []
        for x in sorted(at, key=lambda v: canon.sort_key(kind_of(axis), v)):
            here = at[x]
            hv = [vals[i] for i, _ in here]
            step = step_of([r.std.decimals for _, r in here])
            if max(hv) - min(hv) > step:
                unclear.append(x)
            i0, r0 = here[0]
            points.append({"at": x, "value": str(vals[i0]), "unit": unit,
                           "papers": sorted({r.paper for _, r in here}), "rows": [i for i, _ in here]})
            values.append(vals[i0])
            decimals.append(min(r.std.decimals for _, r in here))
        steps = [step_of([d1, d2]) for d1, d2 in zip(decimals, decimals[1:], strict=False)]
        s = TrendSeries(group=dict(zip(by_cols, g, strict=True)), axis=axis_col, points=points,
                        direction=direction(values, steps))
        if unclear:
            s.direction = "unclear"
            s.note = "the papers give different values at " + ", ".join(unclear)
        ans.trend.append(s)
    parts = []
    for s in ans.trend:
        where = describe(s.group) or "all"
        pts = ", ".join(f"{p['at']}: {_fmt(p['value'], p['unit'])}" for p in s.points)
        papers = ", ".join(sorted({x for p in s.points for x in p["papers"]}))
        parts.append(f"{where}: {s.direction} ({pts}) [{papers}]")
    ans.sentence = (f"{', '.join(n.label for n in spec.subjects)}, {spec.measure.label} by {axis_col.replace('_', ' ')}"
                    f": " + "; ".join(parts) + ".")
    return with_conflicts(ans, used)
