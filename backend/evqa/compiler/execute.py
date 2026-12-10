"""Execute a Spec over evidence Records, all code. An operation runs only when its evidence obligations are met;
no model call follows, so nothing can overrule a failed precondition and the answer text holds only executed facts.

    result = run(spec, records, scope)        # Result: status, answer, obligations, used records, sentence

Record classes (from bind.py statuses over the needs): "in" = every need same; "out" = some need different;
"open" = no need different, at least one silent; "disputed" = the two readings disagree on a need. A stated gap
("0.14 above Y") is never used as a value.

Obligations per operation
- lookup: one "in" value. Several distinct "in" values are all reported (status "several"), never one picked.
- difference: each of the two options has exactly one distinct "in" value, in the same unit.
- extreme, named options: every option has an "in" value, and the winner's value beats every value a rival could
  still have ("open" or "disputed" records of that rival count as possible values).
- extreme, no named options (argmax, runner-up): the candidates are every filled cell of the inspected regions that
  is not "out". The result stands only if no "open" or "disputed" record could reach the asked position, every
  contributing table is regular with no unreadable cell, and at least `position` candidates exist.
- list: the names with an "in" value; names with only "open"/"disputed" values are given apart as "possible".
- series: at least two named "in" values, ordered by the number in their name.
- absence ("not_reported"): only when nothing is "in", "open" or "disputed" AND every region of the absence scope
  (locate.Index.covering) was inspected. Otherwise "not_found" (the search is not bounded) or "not_established"
  (a value was found but a need is silent or disputed for it).

Status: answered | several | qualified | tie | not_established | not_reported | not_found.
"qualified" = the operation ran, but regions of the scope were not inspected, so the result holds for the inspected
sources only.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from evqa.compiler.bind import DIFFERENT, DISPUTED, SAME, SILENT, Record
from evqa.compiler.source import Value
from evqa.compiler.spec import Spec


@dataclass
class Scope:
    """What was looked at: the regions bound, the absence-scope regions not bound, and table read problems."""
    inspected: list[str] = field(default_factory=list)
    screened_out: list[str] = field(default_factory=list)       # paragraphs a screen call found to hold no such number
    uninspected: list[str] = field(default_factory=list)        # absence-scope regions never read
    irregular: list[str] = field(default_factory=list)          # inspected tables with a row that could not be read
    unread_cells: list[str] = field(default_factory=list)       # "<region>:<row>,<col>" with text that is no number
    unlocated: list[str] = field(default_factory=list)          # needs whose words occur nowhere in the corpus

    def bounded(self) -> bool:
        return not self.uninspected and not self.unlocated


@dataclass
class Result:
    status: str
    operation: str
    answer: dict[str, Any] = field(default_factory=dict)
    used: list[str] = field(default_factory=list)               # record ids the answer rests on
    considered: list[str] = field(default_factory=list)         # record ids of the candidate set (incl. used)
    obligations: list[dict[str, Any]] = field(default_factory=list)
    closest: list[str] = field(default_factory=list)            # record ids of near misses shown with an abstention
    sentence: str = ""
    records: dict[str, Record] = field(default_factory=dict)    # every record the run saw, derived ones included

    def open_obligations(self) -> list[dict[str, Any]]:
        return [o for o in self.obligations if o["state"] != "resolved"]


def record_class(rec: Record, spec: Spec) -> str:
    """in | out | open | disputed. A number is a candidate only when its source says what it measures and what it is
    about: a measure or thing need the source is silent on puts the record "out" (it is no evidence for the
    question). Only a condition need may stay "open" (stated nowhere for this number)."""
    states = {n.id: rec.status.get(n.id, SILENT) for n in spec.needs}
    if DIFFERENT in states.values():
        return "out"
    if any(states[n.id] == SILENT for n in spec.needs if n.role in ("measure", "thing")):
        return "out"
    if DISPUTED in states.values():
        return "disputed"
    return "open" if SILENT in states.values() else "in"


def option_of(rec: Record, spec: Spec) -> tuple[str | None, bool]:
    """(the one option the record is agreed to be, whether an option judgment is disputed)."""
    same = [o.id for o in spec.options if rec.status.get(o.id) == SAME]
    disputed = any(rec.status.get(o.id) == DISPUTED for o in spec.options)
    if len(same) == 1:
        return same[0], False
    return None, disputed or len(same) > 1


def _key(name: str) -> str:
    return re.sub(r"[\W_]+", " ", name).strip().casefold()


def _decimals(shown: str) -> int:
    m = re.search(r"\.(\d+)", shown)
    return len(m.group(1)) if m else 0


def _cite(rec: Record) -> str:
    return f"{rec.value.shown}{rec.value.unit} [{rec.id}]"


def _where(rec: Record) -> str:
    lab = rec.labels
    if rec.kind == "cell":
        return f"row \"{lab['row']}\", column \"{lab['column']}\""
    return "sentence"


def _missing_needs(rec: Record, spec: Spec, state: str) -> list[str]:
    return [n.text for n in spec.needs if rec.status.get(n.id, SILENT) == state]


def _better(a: Decimal, b: Decimal, direction: str) -> bool:
    return a > b if direction == "higher" else a < b


def _best(values: list[Decimal], direction: str) -> Decimal:
    return max(values) if direction == "higher" else min(values)


def _abstain(spec: Spec, by: dict[str, list[Record]], scope: Scope, what: str = "") -> Result:
    """No usable value: say which of the different kinds of 'nothing' this is."""
    maybe = by["open"] + by["disputed"]
    res = Result("not_found", spec.operation)
    if maybe:
        res.status = "not_established"
        res.closest = [r.id for r in maybe][:6]
        parts = []
        for r in maybe[:6]:
            silent, disputed = _missing_needs(r, spec, SILENT), _missing_needs(r, spec, DISPUTED)
            why = "; ".join(x for x in (f"not stated: {', '.join(silent)}" if silent else "",
                                        f"readings disagree on: {', '.join(disputed)}" if disputed else "") if x)
            parts.append(f"{_cite(r)} ({why})")
            res.obligations.append({"what": what or "a value meeting every need", "record": r.id,
                                    "state": "disputed" if disputed else "not_stated",
                                    "needs": silent + disputed})
        res.sentence = "Could not be established. Found, but not confirmed for the question: " + "; ".join(parts) + "."
        return res
    near = sorted(by["out"], key=lambda r: len(_missing_needs(r, spec, DIFFERENT)))[:4]
    res.closest = [r.id for r in near]
    tail = ""
    if near:
        tail = " Closest values, reported under something else: " + "; ".join(
            f"{_cite(r)} (differs in: {', '.join(_missing_needs(r, spec, DIFFERENT))})" for r in near) + "."
    if scope.bounded():
        res.status = "not_reported"
        res.obligations.append({"what": what or "a value meeting every need", "state": "unreported",
                                "inspected": len(scope.inspected) + len(scope.screened_out)})
        res.sentence = (f"Not reported: every source region that mentions the measure and the item was read "
                        f"({len(scope.inspected)} read in full, {len(scope.screened_out)} screened), and none "
                        f"states such a value." + tail)
    else:
        res.obligations.append({"what": what or "a value meeting every need", "state": "missing",
                                "uninspected": scope.uninspected[:20], "unlocated": scope.unlocated})
        why = (f"the question's words for {', '.join(scope.unlocated)} occur in no source" if scope.unlocated
               else f"{len(scope.uninspected)} region(s) that mention the measure and the item were not read")
        res.sentence = f"Not found in the sources read; this is not a finding of absence ({why})." + tail
    return res


def _qualify(res: Result, scope: Scope) -> Result:
    """An operation over an open candidate set holds only for what was read."""
    if res.status in ("answered", "tie") and not scope.bounded():
        res.status = "qualified" if res.status == "answered" else res.status
        res.obligations.append({"what": "every region of the scope inspected", "state": "missing",
                                "uninspected": scope.uninspected[:20], "unlocated": scope.unlocated})
        res.sentence += (f" This holds for the {len(scope.inspected)} source region(s) read; "
                         f"{len(scope.uninspected)} more that mention the measure were not read.")
    return res


def _names(rec: Record) -> str:
    return _key(" ".join([rec.name, rec.labels.get("row", ""), rec.labels.get("column", "")]))


def derive(spec: Spec, records: list[Record]) -> list[Record]:
    """Results worked out from a stated gap ("X is 0.14 above Y") and the one confirmed value of the other side,
    in the same paper. Both the gap and the other value must be "in" (every need confirmed for them); the new
    record keeps the gap's place and names both records as its basis."""
    out: list[Record] = []
    plain = [r for r in records if not r.gap and record_class(r, spec) == "in"]
    for g in records:
        if not (g.gap and g.sign and g.than and g.name) or record_class(g, spec) != "in":
            continue
        for own, other in ((g.name, g.than), (g.than, g.name)):      # which side is known: the other, or its own
            if any(_key(own) in _names(r) for r in plain if r.paper == g.paper):
                continue                                             # that side already has a value
            refs = [r for r in plain if r.paper == g.paper and _key(other) in _names(r)]
            if spec.options:
                want = [o.id for o in spec.options if _key(o.text) in _key(other) or _key(other) in _key(o.text)]
                refs = [r for r in refs if option_of(r, spec)[0] in want]
            if len({r.value.value for r in refs}) != 1 or refs[0].value.unit != g.value.unit:
                continue
            up = (g.sign == "above") == (own == g.name)              # is `own` the larger of the two?
            value = refs[0].value.value + (g.value.value if up else -g.value.value)
            new = Record(f"{g.id}~{refs[0].id}", g.region, g.paper, "derived",
                         Value(g.value.part, value, str(value), unit=g.value.unit), dict(g.labels), name=own,
                         basis=[g.id, refs[0].id], status=dict(g.status), readings=dict(g.readings))
            for o in spec.options:
                new.status[o.id] = SAME if _key(o.text) in _key(own) or _key(own) in _key(o.text) else DIFFERENT
            out.append(new)
            break
    return out


def run(spec: Spec, records: list[Record], scope: Scope) -> Result:
    by: dict[str, list[Record]] = {"in": [], "out": [], "open": [], "disputed": [], "gap": []}
    records = [*records, *derive(spec, records)]
    for r in records:
        by["gap" if r.gap else record_class(r, spec)].append(r)
    op = spec.operation
    fn = {"lookup": _lookup, "difference": _difference, "extreme": _extreme_named if spec.options else _extreme_open,
          "list": _list, "series": _series}.get(op)
    if fn is None:
        return Result("not_established", op, sentence="This question does not ask for a number, a name or a list "
                      "that numbers decide; it needs the free-text route.")
    res = fn(spec, by, scope)
    res.considered = res.considered or [r.id for k in ("in", "open", "disputed") for r in by[k]]
    res.records = {r.id: r for r in records}
    return res


def _lookup(spec: Spec, by: dict[str, list[Record]], scope: Scope) -> Result:
    ins = by["in"]
    if not ins:
        return _abstain(spec, by, scope)
    values = sorted({(r.value.value, r.value.unit) for r in ins})
    res = Result("answered" if len(values) == 1 else "several", "lookup", used=[r.id for r in ins])
    res.obligations.append({"what": "one value meeting every need",
                            "state": "resolved" if len(values) == 1 else "ambiguous", "records": res.used})
    res.answer = {"values": [f"{v}{u}" for v, u in values]}
    if len(values) == 1:
        res.sentence = f"{ins[0].value.shown}{ins[0].value.unit} [{'; '.join(r.id for r in ins)}]."
    else:
        res.sentence = ("Several values meet the question, under labels the question does not separate: "
                        + "; ".join(f"{_cite(r)} ({_where(r)})" for r in ins) + ".")
    maybe = by["open"] + by["disputed"]
    if maybe:
        res.sentence += f" {len(maybe)} other value(s) were set aside because a need is not stated or disputed for them."
    return res


def _per_option(spec: Spec, by: dict[str, list[Record]]) -> tuple[dict[str, list[Record]], dict[str, list[Record]],
                                                                    dict[str, list[Record]]]:
    """Per option id: its "in" records, its possible records (open/disputed need, or disputed option), its gaps."""
    ins: dict[str, list[Record]] = {o.id: [] for o in spec.options}
    maybe: dict[str, list[Record]] = {o.id: [] for o in spec.options}
    gaps: dict[str, list[Record]] = {o.id: [] for o in spec.options}
    for cls in ("in", "open", "disputed"):
        for r in by[cls]:
            oid, disputed = option_of(r, spec)
            if oid is not None:
                (ins if cls == "in" else maybe)[oid].append(r)
            elif disputed:
                for o in spec.options:
                    if r.status.get(o.id) in (SAME, DISPUTED):
                        maybe[o.id].append(r)
    for r in by["gap"]:
        oid, _ = option_of(r, spec)
        if oid is not None and record_class(r, spec) != "out":
            gaps[oid].append(r)
    return ins, maybe, gaps


def _option_gaps(spec: Spec, ins: dict, maybe: dict, gaps: dict) -> list[dict[str, Any]]:
    out = []
    for o in spec.options:
        distinct = {r.value.value for r in ins[o.id]}
        if len(distinct) == 1:
            out.append({"what": f"one value for {o.text}", "option": o.id, "state": "resolved",
                        "records": [r.id for r in ins[o.id]]})
        elif len(distinct) > 1:
            out.append({"what": f"one value for {o.text}", "option": o.id, "state": "ambiguous",
                        "records": [r.id for r in ins[o.id]]})
        elif maybe[o.id]:
            r = maybe[o.id][0]
            silent, disputed = _missing_needs(r, spec, SILENT), _missing_needs(r, spec, DISPUTED)
            out.append({"what": f"one value for {o.text}", "option": o.id,
                        "state": "disputed" if disputed or not silent else "not_stated",
                        "needs": silent + disputed, "records": [x.id for x in maybe[o.id]]})
        elif gaps[o.id]:
            out.append({"what": f"one value for {o.text}", "option": o.id, "state": "gap_only",
                        "records": [x.id for x in gaps[o.id]]})
        else:
            out.append({"what": f"one value for {o.text}", "option": o.id, "state": "missing"})
    return out


def _say_gaps(spec: Spec, obligations: list[dict[str, Any]], records: dict[str, Record]) -> str:
    text = {o.id: o.text for o in spec.options}
    parts = []
    for ob in obligations:
        name = text.get(ob.get("option", ""), "")
        shown = "; ".join(_cite(records[i]) for i in ob.get("records", [])[:3] if i in records)
        if ob["state"] == "resolved":
            parts.append(f"{name}: {shown}")
        elif ob["state"] == "missing":
            parts.append(f"{name}: no value found in the sources read")
        elif ob["state"] == "not_stated":
            parts.append(f"{name}: found {shown}, but not stated for it: {', '.join(ob['needs'])}")
        elif ob["state"] == "disputed":
            parts.append(f"{name}: found {shown}, but the two readings disagree")
        elif ob["state"] == "gap_only":
            parts.append(f"{name}: given only as a gap to another value ({shown})")
        elif ob["state"] == "ambiguous":
            parts.append(f"{name}: several values fit ({shown})")
    return "; ".join(parts)


def _difference(spec: Spec, by: dict[str, list[Record]], scope: Scope) -> Result:
    ins, maybe, gaps = _per_option(spec, by)
    obligations = _option_gaps(spec, ins, maybe, gaps)
    records = {r.id: r for rs in by.values() for r in rs}
    res = Result("not_established", "difference", obligations=obligations)
    if any(o["state"] != "resolved" for o in obligations):
        res.closest = [i for o in obligations for i in o.get("records", [])][:6]
        res.sentence = "The difference could not be computed. " + _say_gaps(spec, obligations, records) + "."
        return res
    a, b = ins[spec.options[0].id][0], ins[spec.options[1].id][0]
    if a.value.unit != b.value.unit:
        res.obligations.append({"what": "both values in the same unit", "state": "rejected",
                                "units": [a.value.unit, b.value.unit]})
        res.sentence = (f"The difference was not computed: the two values are in different units "
                        f"({_cite(a)} and {_cite(b)}).")
        return res
    res.obligations.append({"what": "both values in the same unit", "state": "resolved"})
    places = max(_decimals(a.value.shown), _decimals(b.value.shown))
    change = (b.value.value - a.value.value).quantize(Decimal(1).scaleb(-places))
    res.status = "answered"
    res.used = [r.id for o in spec.options for r in ins[o.id]]
    res.answer = {"from": str(a.value.value), "to": str(b.value.value), "change": str(change),
                  "direction": "rise" if change > 0 else "fall" if change < 0 else "none", "unit": a.value.unit}
    res.sentence = (f"{spec.options[0].text}: {_cite(a)}; {spec.options[1].text}: {_cite(b)}; "
                    f"change {'+' if change > 0 else ''}{change}{a.value.unit}.")
    if a.region != b.region:
        res.status = "qualified"
        res.obligations.append({"what": "both values from one source region", "state": "missing"})
        res.sentence += " The two values come from different source regions; other circumstances may differ."
    return res


def _extreme_named(spec: Spec, by: dict[str, list[Record]], scope: Scope) -> Result:
    ins, maybe, gaps = _per_option(spec, by)
    obligations = _option_gaps(spec, ins, maybe, gaps)
    records = {r.id: r for rs in by.values() for r in rs}
    direction = spec.direction or "higher"
    res = Result("not_established", "extreme", obligations=obligations)
    res.considered = [r.id for o in spec.options for r in ins[o.id] + maybe[o.id]]
    unresolved = [o for o in obligations if o["state"] not in ("resolved", "ambiguous")]
    if unresolved:
        res.closest = [i for o in obligations for i in o.get("records", [])][:8]
        res.sentence = ("No winner can be named: not every option has a confirmed value. "
                        + _say_gaps(spec, obligations, records) + ".")
        return res
    units = {r.value.unit for o in spec.options for r in ins[o.id]}
    if len(units) > 1:
        res.obligations.append({"what": "all values in the same unit", "state": "rejected", "units": sorted(units)})
        res.sentence = "No winner can be named: the options' values are in different units."
        return res
    best = {o.id: _best([r.value.value for r in ins[o.id]], direction) for o in spec.options}
    worst = {o.id: _best([r.value.value for r in ins[o.id]], "lower" if direction == "higher" else "higher")
             for o in spec.options}
    possible = {o.id: _best([r.value.value for r in ins[o.id] + maybe[o.id]], direction) for o in spec.options}
    order = sorted(spec.options, key=lambda o: best[o.id], reverse=direction == "higher")
    pos = min(spec.position, len(order)) - 1
    pick = order[pos]
    shown = "; ".join(f"{o.text} {_cite(next(r for r in ins[o.id] if r.value.value == best[o.id]))}" for o in order)
    res.used = [r.id for o in spec.options for r in ins[o.id]]
    ties = [o for o in order if best[o.id] == best[pick.id] and o.id != pick.id]
    if ties and all(best[o.id] == worst[o.id] for o in [pick, *ties]):
        res.status = "tie"
        res.answer = {"tie": [pick.text, *[o.text for o in ties]], "values": {o.text: str(best[o.id]) for o in order}}
        res.sentence = f"Tie between {', '.join([pick.text, *[o.text for o in ties]])}. Values: {shown}."
        return res
    above, below = order[:pos], order[pos + 1:]
    safe = all(_better(worst[pick.id], possible[o.id], direction) for o in below) and \
        all(_better(worst[o.id], _best([r.value.value for r in ins[pick.id] + maybe[pick.id]], direction), direction)
            for o in above)
    if not safe:
        res.obligations.append({"what": "the winner's value beats every value a rival could still have",
                                "state": "ambiguous"})
        res.sentence = ("No winner can be named with certainty: an option has several fitting values, or a value "
                        f"whose needs are not all confirmed, that could change the order. Values: {shown}.")
        return res
    res.obligations.append({"what": "the winner's value beats every value a rival could still have",
                            "state": "resolved"})
    res.status = "answered"
    res.answer = {"winner": pick.text, "values": {o.text: str(best[o.id]) for o in order}}
    res.sentence = f"{pick.text}. Values: {shown}."
    return res


def _table_problems(scope: Scope, regions: set[str]) -> list[str]:
    bad = [r for r in scope.irregular if r in regions]
    bad += [c for c in scope.unread_cells if c.rpartition(":")[0] in regions]
    return bad


def _extreme_open(spec: Spec, by: dict[str, list[Record]], scope: Scope) -> Result:
    ins, maybe = by["in"], by["open"] + by["disputed"]
    if not ins:
        return _abstain(spec, by, scope)
    direction = spec.direction or "higher"
    res = Result("not_established", "extreme", considered=[r.id for r in ins + maybe])
    units = {r.value.unit for r in ins}
    if len(units) > 1:
        res.obligations.append({"what": "all values in the same unit", "state": "rejected", "units": sorted(units)})
        res.sentence = "No ranking was made: the candidate values are in different units."
        return res
    unread = _table_problems(scope, {r.region for r in ins})
    if unread:
        res.obligations.append({"what": "every candidate cell of the source tables readable", "state": "rejected",
                                "cells": unread})
        res.sentence = ("No ranking was made: a source table holds a row or cell that could not be read "
                        f"({', '.join(unread[:4])}), so a candidate may be missing.")
        return res
    names: dict[str, list[Record]] = {}
    for r in ins:
        names.setdefault(_key(r.name), []).append(r)
    top = {k: _best([r.value.value for r in rs], direction) for k, rs in names.items()}
    order = sorted(names, key=lambda k: top[k], reverse=direction == "higher")
    shown = "; ".join(f"{names[k][0].name} {_cite(next(r for r in names[k] if r.value.value == top[k]))}"
                      for k in order)
    res.obligations.append({"what": "the candidates listed from the source regions, not from retrieved text",
                            "state": "resolved", "candidates": len(ins) + len(maybe),
                            "regions": sorted({r.region for r in ins + maybe})})
    if len(order) < spec.position:
        res.obligations.append({"what": f"at least {spec.position} candidates", "state": "missing"})
        res.sentence = f"Position {spec.position} cannot be given: only {len(order)} candidate(s) fit. Values: {shown}."
        return res
    pick = order[spec.position - 1]
    above = set(order[:spec.position - 1])
    limit = top[pick]
    blockers = [m for m in maybe if not _better(limit, m.value.value, direction) and _key(m.name) not in above
                and not (spec.position == 1 and _key(m.name) == pick)]
    if blockers:
        res.obligations.append({"what": "no unconfirmed candidate could reach the asked position",
                                "state": "not_stated" if any(record_class(b, spec) == "open" for b in blockers)
                                else "disputed", "records": [b.id for b in blockers]})
        res.closest = [b.id for b in blockers][:6]
        why = "; ".join(f"{b.name} {_cite(b)} ("
                        + ", ".join(_missing_needs(b, spec, SILENT) + _missing_needs(b, spec, DISPUTED))
                        + " not confirmed)" for b in blockers[:4])
        res.sentence = (f"No answer can be given with certainty. Confirmed values: {shown}. But these candidates "
                        f"could rank at or above the asked position and are not confirmed: {why}.")
        return res
    res.obligations.append({"what": "no unconfirmed candidate could reach the asked position", "state": "resolved"})
    res.used = [r.id for r in ins]
    ties = [k for k in order if top[k] == limit and k != pick]
    if ties:
        res.status = "tie"
        res.answer = {"tie": [names[k][0].name for k in [pick, *ties]], "ranking": [[names[k][0].name, str(top[k])]
                                                                                    for k in order]}
        res.sentence = f"Tie at position {spec.position}: {', '.join(names[k][0].name for k in [pick, *ties])}. Values: {shown}."
        return _qualify(res, scope)
    res.status = "answered"
    res.answer = {"winner": names[pick][0].name, "position": spec.position,
                  "ranking": [[names[k][0].name, str(top[k])] for k in order]}
    res.sentence = f"{names[pick][0].name}. Values: {shown}."
    return _qualify(res, scope)


def _list(spec: Spec, by: dict[str, list[Record]], scope: Scope) -> Result:
    ins, maybe = by["in"], by["open"] + by["disputed"]
    if not ins and not maybe:
        return _abstain(spec, by, scope)
    names: dict[str, list[Record]] = {}
    for r in ins:
        names.setdefault(_key(r.name), []).append(r)
    possible: dict[str, list[Record]] = {}
    for r in maybe + [g for g in by["gap"] if g.name and record_class(g, spec) != "out"]:
        if _key(r.name) not in names:
            possible.setdefault(_key(r.name), []).append(r)
    res = Result("answered" if names else "not_established", "list", used=[r.id for r in ins],
                 considered=[r.id for r in ins + maybe])
    res.answer = {"items": sorted(rs[0].name for rs in names.values()),
                  "possible": sorted(rs[0].name for rs in possible.values())}
    res.obligations.append({"what": "the candidates listed from the source regions, not from retrieved text",
                            "state": "resolved", "regions": sorted({r.region for r in ins + maybe})})
    res.sentence = "; ".join(f"{rs[0].name} ({_cite(rs[0])})" for _, rs in sorted(names.items())) + "."
    if possible:
        res.obligations.append({"what": "every candidate confirmed or ruled out", "state": "not_stated",
                                "records": [rs[0].id for rs in possible.values()]})
        res.sentence += " Possibly also (a need is not confirmed for them): " + "; ".join(
            f"{rs[0].name} ({_cite(rs[0])})" for _, rs in sorted(possible.items())) + "."
    return _qualify(res, scope)


def _series(spec: Spec, by: dict[str, list[Record]], scope: Scope) -> Result:
    ins = by["in"]
    if not ins:
        return _abstain(spec, by, scope)
    points: dict[str, Record] = {}
    clash = False
    for r in ins:
        k = _key(r.name)
        if k in points and points[k].value.value != r.value.value:
            clash = True
        points.setdefault(k, r)

    def amount(r: Record) -> Decimal | None:
        m = re.search(r"\d+(?:,\d{3})*(?:\.\d+)?", r.name)
        return Decimal(m.group().replace(",", "")) if m else None
    res = Result("not_established", "series", considered=[r.id for r in ins])
    if clash or len(points) < 2 or any(amount(r) is None for r in points.values()):
        res.obligations.append({"what": "two or more values, each at one named amount", "state": "ambiguous"
                                if clash else "missing"})
        res.sentence = ("No series could be built: " + ("one amount has several values" if clash else
                        "fewer than two values with a numbered amount fit") + ". Values: "
                        + "; ".join(f"{r.name} {_cite(r)}" for r in ins) + ".")
        return res
    rows = sorted(points.values(), key=amount)
    steps = [b.value.value - a.value.value for a, b in zip(rows, rows[1:], strict=False)]
    shape = "rises" if all(s > 0 for s in steps) else "falls" if all(s < 0 for s in steps) else \
        "flat" if all(s == 0 for s in steps) else "mixed"
    places = max(_decimals(r.value.shown) for r in rows)
    change = (rows[-1].value.value - rows[0].value.value).quantize(Decimal(1).scaleb(-places))
    res.status, res.used = "answered", [r.id for r in rows]
    res.answer = {"points": [[r.name, str(r.value.value)] for r in rows], "shape": shape, "change": str(change)}
    res.obligations.append({"what": "two or more values, each at one named amount", "state": "resolved"})
    res.sentence = (f"{shape}: " + "; ".join(f"{r.name} {_cite(r)}" for r in rows)
                    + f"; first to last {'+' if change > 0 else ''}{change}.")
    return _qualify(res, scope)
