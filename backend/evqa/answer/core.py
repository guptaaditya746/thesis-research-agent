"""Answer: rows -> answer table, best-groups and one plain sentence. Code only, no LLM.

    answer = run(spec, rows, links)

The table has the question's columns (docs/design/evqa-protocol.md): subject, measure, value, paper, quote, and one
cell per column (the Spec's open columns and the ones found in the papers). Every cell is read by its column's type
(answer/canon.py): amounts by number and unit, names by canonical text; cells that mean the same share one wording.

Rows used: quote_ok, not dropped, a readable value, a spec subject (any when the question names none), and the
question's fixed columns matched: a row fits only when its cell set is linked "same" to the question
(extract/links.py; amounts are compared by code there); "unknown" goes to Answer.cant_tell (shown, never used or
silently dropped). Rows whose cell sets are linked "same" share one wording per cell (the component's first set).

lookup  one AnswerRow per distinct combination of cells and value; rows of different papers with the same cells and
        the same value share one AnswerRow, different values stay apart (a conflict stays visible).
best    candidates = the spec's subjects (Spec.by ""), else the values of column Spec.by. The question's other open
        columns split the rows into groups, one winner per group; columns found in the papers are each candidate's
        own cells (shown with its value, not split): each candidate counts with its best value. The winner must beat
        the runner-up by more than the rounding step of the printed values (one unit of the last decimal), else
        "tie". A candidate with no row in a group makes it "not_reported". Direction from spec.higher_is_better.
effect, trend, list: answer/effect.py, answer/trend.py, answer/papers.py.
conflicts (every type): rows of two or more papers for the same fact (subject, comparator, every open setting cell)
        whose values differ by more than the rounding step are listed in Answer.conflicts, every value kept, and the
        sentence says so. Rows within the step are not a conflict.
No row fits the spec exactly -> not_reported, "Not reported in the papers." A near miss (same subject, another
setting than the question fixes) does not fit and is never used to answer.
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from evqa import norm
from evqa.answer import canon
from evqa.contracts import (QUESTION, Answer, AnswerRow, BestGroup, CantTell, Conflict, Dimension, Link, Row,
                            SettingSet, Spec)

NOT_REPORTED = "Not reported in the papers."
NOT_STATED = "not stated"
SUBJECT = "subject"


# ---------------------------------------------------------------- links
@dataclass
class LinkView:
    """Accepted links and the columns of one question. `fit[set id]` = the question link's verdict; `rep[set id]` =
    the representative set of its "same" component (extract/links.components)."""
    fixed: set[str] = field(default_factory=set)        # fixed setting column keys the question links decide
    cols: dict[str, Dimension] = field(default_factory=dict)
    fit: dict[str, Link] = field(default_factory=dict)
    rep: dict[str, str] = field(default_factory=dict)
    sets: dict[str, SettingSet] = field(default_factory=dict)
    cant: dict[int, str] = field(default_factory=dict)  # row index -> reason (filled while fitting)


_VIEW: ContextVar[LinkView | None] = ContextVar("links", default=None)


def link_view(spec: Spec, rows: list[Row], links: list[Link]) -> LinkView:
    from evqa.extract import links as linking
    view = LinkView(fixed={d.key for d in linking.fixed_dims(spec)}, cols={d.key: d for d in spec.dimensions})
    view.fit = {lk.b: lk for lk in links if lk.a == QUESTION}
    view.rep = linking.components(links)
    view.sets = {r.setting_set.id: r.setting_set for r in rows if r.setting_set}
    return view


def _view() -> LinkView:
    return _VIEW.get() or LinkView()


def kind_of(key: str) -> str:
    """The column's type (name, number, ordered); the subject is a name."""
    d = _view().cols.get(key)
    return d.type if d is not None else "name"


def _fit_by_links(i: int | None, row: Row, view: LinkView) -> bool:
    """A row fits the fixed columns only when its cell set is linked "same" to the question; unknown (or no set) is
    recorded as can't tell, never used and never silently dropped."""
    if not view.fixed:
        return True
    reason = ""
    if row.setting_set is None:
        reason = "no cells were read for this value"
    else:
        lk = view.fit.get(row.setting_set.id)
        if lk is None:
            reason = "its settings were not compared with the question"
        elif lk.verdict == "same":
            return True
        elif lk.verdict == "different":
            return False
        else:
            reason = lk.note or "the settings could not be linked to the question"
    if i is not None:
        view.cant[i] = reason
    return False


# ---------------------------------------------------------------- helpers
def unit_symbol(iri: str) -> str:
    return norm.units().get(iri, {}).get("symbol", iri.rsplit("/", 1)[-1].rsplit("#", 1)[-1]) if iri else ""


def number(row: Row) -> Decimal | None:
    """The row's single value (a range counts by its middle)."""
    s = row.std
    if s is None:
        return None
    if s.value:
        return Decimal(s.value)
    if s.low is not None and s.high is not None:
        return (Decimal(s.low) + Decimal(s.high)) / 2
    return None


def shown(row: Row) -> str:
    s = row.std
    assert s is not None
    return s.value if s.value else f"{s.low} to {s.high}"


def cell(row: Row, key: str) -> str:
    """What the table shows for a column: the row's cell (in the wording of its "same" component), or "not stated"."""
    if key == SUBJECT:
        return row.subject
    own = row.setting_set
    if own is None:
        return NOT_STATED
    view = _view()
    d = view.cols.get(key)
    rep = view.rep.get(own.id, own.id)
    if d is not None and d.kind == "setting" and rep != own.id and rep in view.sets:   # linked "same": one wording
        got = next((x for x in view.sets[rep].settings if x.dimension == key), None)
        if got is not None and got.value.strip() and got.value != NOT_STATED:
            return got.value
    mine = next((x for x in own.settings if x.dimension == key), None)
    return mine.value if mine is not None and mine.value.strip() else NOT_STATED


def fits(row: Row, spec: Spec, *, need_number: bool = True, index: int | None = None) -> bool:
    """The row answers the spec exactly: checked quote, a spec subject (any subject when the spec has none), and
    every column the question fixes (question links). `need_number` False (list): a row without a readable value
    still shows the subject was tested."""
    if not row.quote_ok or row.dropped:
        return False
    if need_number and (row.std is None or number(row) is None):
        return False
    if spec.subjects and row.subject.lower() not in {s.label.lower() for s in spec.subjects}:
        return False
    return _fit_by_links(index, row, _view())


def _group_cells(rows: list[tuple[int, Row]], key: str) -> dict[int, str]:
    """Cell text per row index; cells whose canonical value is the same get one wording (the first seen)."""
    kind = kind_of(key)
    first: dict[str, str] = {}
    out = {}
    for i, r in rows:
        text = cell(r, key)
        c = canon.value(kind, text) if key != SUBJECT else text.lower()
        out[i] = first.setdefault(c, text) if c else NOT_STATED
    return out


def _sort(cells: dict[str, str], keys: list[str]) -> tuple:
    order = sorted(keys, key=lambda k: 0 if k == SUBJECT else 1)
    return tuple(canon.sort_key(kind_of(k), cells.get(k, "")) for k in order)


def _common_unit(rows: list[tuple[int, Row]]) -> tuple[str, dict[int, Decimal]]:
    """Values converted to the first row's unit; rows of another kind of unit are left out."""
    unit = rows[0][1].std.unit if rows and rows[0][1].std else ""
    vals: dict[int, Decimal] = {}
    for i, r in rows:
        v, u = number(r), r.std.unit if r.std else ""
        if v is None:
            continue
        if u == unit:
            vals[i] = v
        else:
            try:
                if norm.units()[u]["dimension"] == norm.units()[unit]["dimension"] and {u, unit} != {norm.PP, norm.PERCENT}:
                    vals[i] = v * norm.factor(u, unit)
            except KeyError:
                pass
    return unit, vals


def table(rows: list[tuple[int, Row]], keys: list[str], extra: dict[int, dict[str, str]] | None = None
          ) -> list[AnswerRow]:
    """One AnswerRow per distinct (cells, value); rows giving the same value for the same cells share one."""
    per = {k: _group_cells(rows, k) for k in keys}
    out: list[AnswerRow] = []
    for i, r in rows:
        cells = {k: per[k][i] for k in keys}
        if extra and i in extra:
            cells = {**extra[i], **cells}
        twin = next((a for a in out if a.cells == cells and a.unit == r.std.unit and a.value == shown(r)), None)
        if twin is None:
            out.append(AnswerRow(cells=cells, value=shown(r), unit=r.std.unit, rows=[i]))
        else:
            twin.rows.append(i)
    out.sort(key=lambda a: _sort(a.cells, list(a.cells)))
    return out


def _fmt(value: str | Decimal, unit: str) -> str:
    return f"{value} {unit_symbol(unit)}".strip()


def shown_columns(spec: Spec) -> list[str]:
    """The open setting columns and the result columns the table shows (in the Spec's order)."""
    return [d.key for d in spec.dimensions if not d.fixed_value]


def label(key: str) -> str:
    d = _view().cols.get(key)
    return f"{key} (found in the papers)" if d is not None and d.source == "paper" else key


def describe(cells: dict[str, str]) -> str:
    """'key value' pairs of the stated cells, for the sentence."""
    return ", ".join(f"{k.replace('_', ' ')} {v}" if k != SUBJECT else v for k, v in cells.items()
                     if v and v != NOT_STATED)


# ---------------------------------------------------------------- lookup
def lookup(spec: Spec, rows: list[Row]) -> Answer:
    used = [(i, r) for i, r in enumerate(rows) if fits(r, spec, index=i)]
    cols = shown_columns(spec)
    if (len(spec.subjects) != 1) and SUBJECT not in cols:
        cols = [SUBJECT, *cols]
    ans = Answer(qid=spec.qid, type="lookup", columns=[label(c) for c in cols])
    if not used:
        ans.not_reported, ans.sentence = True, NOT_REPORTED
        return ans
    ans.table = table(used, cols)
    head = ", ".join(s.label for s in spec.subjects)
    fixed = "; ".join(f"{d.key.replace('_', ' ')} {d.fixed_value}" for d in spec.fixed_dims())
    vs = f" vs {spec.comparator.label}" if spec.comparator else ""
    values = "; ".join(f"{describe(a.cells) or 'as reported'}: {_fmt(a.value, a.unit)} "
                       f"[{', '.join(sorted({rows[i].paper for i in a.rows}))}]" for a in ans.table)
    ans.sentence = (f"{head}{vs}, {spec.measure.label}{' (' + fixed + ')' if fixed else ''}: "
                    f"{len(ans.table)} value(s) reported - {values}.")
    return with_conflicts(ans, used)


# ---------------------------------------------------------------- best
def step_of(decimals: list[int]) -> Decimal:
    """Rounding step of printed values: one unit of the last decimal of the less precise one."""
    return Decimal(1).scaleb(-min(decimals)) if decimals else Decimal(0)


def best(spec: Spec, rows: list[Row]) -> Answer:
    cand = spec.by or SUBJECT
    used = [(i, r) for i, r in enumerate(rows) if fits(r, spec, index=i)]
    others = [c for c in shown_columns(spec) if c != cand and _view().cols.get(c) and _view().cols[c].kind == "setting"]
    group_by = [c for c in others if _view().cols[c].source == "question"]
    own = [c for c in others if c not in group_by] + [d.key for d in spec.dimensions if d.kind == "result"]
    ans = Answer(qid=spec.qid, type="best", columns=[label(cand), *[label(c) for c in group_by + own]])
    if not used:
        ans.not_reported, ans.sentence = True, NOT_REPORTED
        return ans
    hib = spec.higher_is_better
    direction_note = "" if hib is not None else "direction not given; lower taken as better"
    hib = bool(hib)
    cand_of = _group_cells(used, cand)
    if cand == SUBJECT:
        candidates = [s.label for s in spec.subjects]
    else:
        candidates = sorted({c for c in cand_of.values() if c != NOT_STATED}, key=lambda c: canon.sort_key(
            kind_of(cand), c))
    ans.table = table(used, group_by + own, extra={i: {cand: cand_of[i]} for i, _ in used})
    unit, vals = _common_unit(used)
    group_cells = {k: _group_cells(used, k) for k in group_by}
    own_cells = {k: _group_cells(used, k) for k in own}
    groups: dict[tuple[str, ...], list[int]] = {}
    for i, _ in used:
        if i in vals and cand_of[i] != NOT_STATED:
            groups.setdefault(tuple(group_cells[k][i] for k in group_by), []).append(i)
    order = sorted(groups, key=lambda g: tuple(canon.sort_key(kind_of(k), v) for k, v in zip(group_by, g, strict=True)))
    by_idx = dict(used)
    for g in order:
        bestrow: dict[str, int] = {}
        for i in groups[g]:
            c = cand_of[i]
            if c not in bestrow or (vals[i] > vals[bestrow[c]] if hib else vals[i] < vals[bestrow[c]]):
                bestrow[c] = i
        ranked = sorted(bestrow.items(), key=lambda kv: vals[kv[1]], reverse=hib)
        bg = BestGroup(group=dict(zip(group_by, g, strict=True)),
                       ranking=[{"candidate": c, "value": str(vals[i]), "unit": unit,
                                 "cells": {k: own_cells[k][i] for k in own},
                                 "papers": sorted({by_idx[j].paper for j in groups[g]
                                                   if cand_of[j] == c and vals[j] == vals[i]}),
                                 "rows": [j for j in groups[g] if cand_of[j] == c and vals[j] == vals[i]]}
                                for c, i in ranked],
                       missing=[c for c in candidates if c not in bestrow])
        notes = [direction_note] if direction_note else []
        if bg.missing and len(ranked) < 2:
            bg.status, bg.winner = "not_reported", None
            notes.append("not reported for " + ", ".join(bg.missing))
        elif len(ranked) < 2:
            bg.status, bg.winner = "winner", ranked[0][0]
            notes.append("only one candidate reported")
        else:
            (w, wi), (_, ri) = ranked[0], ranked[1]
            margin = abs(vals[wi] - vals[ri])
            step = step_of([by_idx[wi].std.decimals, by_idx[ri].std.decimals])
            bg.margin = str(margin)
            if margin > step:
                bg.status, bg.winner = "winner", w
            else:
                bg.status, bg.winner = "tie", None
                notes.append(f"{ranked[0][0]} and {ranked[1][0]} differ by {margin}, not more than the rounding {step}")
            if bg.missing:
                notes.append("best of the candidates reported; not reported for " + ", ".join(bg.missing))
        bg.note = "; ".join(notes)
        ans.groups.append(bg)
    ans.sentence = _best_sentence(spec, ans, cand)
    return with_conflicts(ans, used)


def _best_sentence(spec: Spec, ans: Answer, cand: str) -> str:
    parts = []
    for g in ans.groups:
        where = describe(g.group) or "all"
        top = g.ranking[0] if g.ranking else None

        def how(entry: dict[str, Any]) -> str:
            own = describe(entry["cells"])
            return f"{_fmt(entry['value'], entry['unit'])}{', ' + own if own else ''} [{', '.join(entry['papers'])}]"
        rest = "; ".join(f"{e['candidate']} {how(e)}" for e in g.ranking[1:])
        missing = f"; not reported for {', '.join(g.missing)}" if g.missing else ""
        if g.status == "not_reported":
            parts.append(f"{where}: not reported for {', '.join(g.missing)}"
                         + (f" (only {top['candidate']} {how(top)})" if top else ""))
        elif g.status == "tie":
            parts.append(f"{where}: tie between {g.ranking[0]['candidate']} ({how(g.ranking[0])}) and "
                         f"{g.ranking[1]['candidate']} ({how(g.ranking[1])}){missing}")
        elif top and len(g.ranking) > 1:
            parts.append(f"{where}: {g.winner} is best ({how(top)}), ahead of {g.ranking[1]['candidate']} by "
                         f"{_fmt(g.margin or '', top['unit'])}; others: {rest}{missing}")
        elif top:
            parts.append(f"{where}: {g.winner} ({how(top)}), the only candidate reported{missing}")
    what = "subject" if cand == SUBJECT else cand.replace("_", " ")
    return f"Best {what} for {spec.measure.label}: " + "; ".join(parts) + "."


# ---------------------------------------------------------------- conflicts (every type)
def _fact_key(row: Row, keys: list[str]) -> tuple[str, ...]:
    return (row.subject.lower(), canon.plain(row.comparator or ""),
            *(canon.value(kind_of(k), cell(row, k)) for k in keys))


def conflicts(used: list[tuple[int, Row]]) -> list[Conflict]:
    """Facts that two or more papers report with values further apart than the rounding step (module doc)."""
    keys = [k for k, d in _view().cols.items() if not d.fixed_value and d.kind == "setting"]
    by: dict[tuple[str, ...], list[tuple[int, Row]]] = {}
    for i, r in used:
        if r.std is not None and number(r) is not None:
            by.setdefault(_fact_key(r, keys), []).append((i, r))
    out: list[Conflict] = []
    for group in by.values():
        if len({r.paper for _, r in group}) < 2:
            continue
        unit, vals = _common_unit(group)
        kept = [(i, r) for i, r in group if i in vals]
        if len({r.paper for _, r in kept}) < 2:
            continue
        hi, lo = max(vals[i] for i, _ in kept), min(vals[i] for i, _ in kept)
        step = step_of([r.std.decimals for _, r in kept])
        if hi - lo <= step:
            continue
        first = kept[0][1]
        cells = {SUBJECT: first.subject, **({"comparator": first.comparator} if first.comparator else {}),
                 **{k: cell(first, k) for k in keys}}
        cells = {k: v for k, v in cells.items() if v and v != NOT_STATED}
        out.append(Conflict(cells=cells, spread=str(hi - lo), step=str(step), unit=unit,
                            values=[{"paper": r.paper, "value": str(vals[i]), "unit": unit, "rows": [i],
                                     "cells": {d.key: cell(r, d.key) for d in _view().cols.values()
                                               if d.kind == "setting" and cell(r, d.key) != NOT_STATED}}
                                    for i, r in sorted(kept, key=lambda x: (x[1].paper, vals[x[0]]))]))
    out.sort(key=lambda c: tuple(sorted(c.cells.items())))
    return out


def with_conflicts(ans: Answer, used: list[tuple[int, Row]]) -> Answer:
    """Adds Answer.conflicts and one clause per conflict to the sentence (nothing when there is none)."""
    ans.conflicts = conflicts(used)
    if ans.conflicts:
        said = "; ".join(describe(c.cells) + ": " + " vs ".join(
            f"{v['paper']} {_fmt(v['value'], v['unit'])}" for v in c.values) for c in ans.conflicts)
        ans.sentence = f"{ans.sentence} The papers disagree - {said}."
    return ans


def run(spec: Spec, rows: list[Row], links: list[Link] | None = None) -> Answer:
    """The answer to `spec` (with every column: the Spec's and the ones found in the papers) from Extract's rows
    (indexes in AnswerRow.rows / ranking rows refer to `rows`). `links` (extract/links.py): fit to the question's
    fixed columns and grouping by accepted links; values whose fit is unknown go to Answer.cant_tell."""
    view = link_view(spec, rows, links or [])
    token = _VIEW.set(view)
    try:
        ans = _run(spec, rows)
    finally:
        _VIEW.reset(token)
    ans.cant_tell = [CantTell(row=i, paper=rows[i].paper, value=shown(rows[i]) if rows[i].std else rows[i].raw,
                              reason=why) for i, why in sorted(view.cant.items())]
    if ans.cant_tell:   # the sentence states only values that fit; the others stay in Answer.cant_tell (the UI shows
        # them with their reasons). Their papers and reasons are named, their numbers are not: a value whose settings
        # do not match the question is not an answer to it.
        by_paper: dict[str, set[str]] = {}
        for c in ans.cant_tell:
            by_paper.setdefault(c.paper, set()).add(c.reason)
        said = "; ".join(f"{p} ({'; '.join(sorted(r))})" for p, r in sorted(by_paper.items()))
        ans.sentence = (f"{ans.sentence} {len(ans.cant_tell)} other value(s) were not used because their settings "
                        f"could not be matched to the question: {said}.").strip()
    return ans


def _run(spec: Spec, rows: list[Row]) -> Answer:
    if spec.type == "best":
        return best(spec, rows)
    if spec.type == "effect":
        from evqa.answer.effect import effect
        return effect(spec, rows)
    if spec.type == "trend":
        from evqa.answer.trend import trend
        return trend(spec, rows)
    if spec.type == "list":
        from evqa.answer.papers import papers
        return papers(spec, rows)
    return lookup(spec, rows)
