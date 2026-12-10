"""Evidence execution: the model points at values by id; code fetches them, checks what the operation needs and
computes. A failed check is returned as a failure and cannot be turned into an answer by the model.

    out = compute(kit, spec, question)       # {"status", "sentence", "values", "names", "used", "checks", ...}
    out = absent(kit, spec, question)        # a bounded "nothing" (not found / not reported / only in a figure ...)
    out = points(kit, spec, question)        # a descriptive answer: sentences, each with a quoted passage

Pointing:
  "P4/T2/r3c2"            one table cell (":spread", ":low", ":high" = the number after ± or inside [low, high])
  "P4/p17#2"              the second number of a paragraph
  "P4/T2/r4x3"            the third cell of a BROKEN row, counted as written. The reader does not vouch for its
                          column, so any result that uses it is "qualified" and says so.
  {"table": "P4/T2", "column": "c2", "rows": "all", "except": {"r8": "why this row does not count"},
   "unknown": {"r3": "the paper does not say whether this row meets the condition"}}
                          a whole column: code lists every row itself, so no candidate can be forgotten. A row
                          under "unknown" is treated like an unreadable one: it is set aside only when its own value
                          proves it cannot change the result, otherwise the result is qualified and names it.
                          A broken row or unread cell cannot be put under "except": it stays an unresolved candidate.

Operations and what code requires (`checks`):
  value        the pointed-at value(s); different values -> status "several".
  difference   a - b.
  extreme      max or min at a position (1 = best, 2 = runner-up) over whole columns, or over two or more named
               values when the question itself names the candidates (each label must stand in the question as a
               whole word, or an alias quote must tie the question's name to the label). Ties are reported.
  filter/count the rows of whole columns that pass a bound; the bound's number must be a number of the question.
  list         the rows of whole columns that have a value at all.
  trend        one whole column read along another column of the same table ("by": the column that holds the
               steps, e.g. a year or a size); code orders the rows by it and names the direction.
Always:
  - every id exists and was shown in full in this session;
  - a scope is declared and every value lies inside it; a "Table N" in the question limits the tables; a paper
    named by title needs a reason for evidence from elsewhere;
  - values that are compared share unit, cut-off mark (@k) and cell part; columns with different headers need a
    stated reason why they hold the same measure ("same_measure");
  - second reports: for every pointed-at cell, other cells with the same row texts under the same column header
    must be included or dismissed under "others" with a reason. The sweep covers the declared scope when the
    question names a paper by title or a table by number, and the whole corpus otherwise;
  - whole columns: other tables that hold the words shared by the selected column and the question must be selected
    too or dismissed under "considered" (same reach as above), so no table is silently left out;
  - rows that cannot be read are unresolved candidates: set aside only by proof from their own numbers, else the
    result is "qualified" and names them;
  - every reason is a real phrase (at least three words).
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from typing import Any

from evqa.research.structure import NUMBER, Figure, Para, Table, dec
from evqa.research.tools import Toolkit

CELL_REF = re.compile(r"^([^/\s]+/T\w+)/(r\d+)(c\d+)(?::(spread|low|high))?$")
LOOSE_REF = re.compile(r"^([^/\s]+/T\w+)/(r\d+)x(\d+)$")
NUM_REF = re.compile(r"^([^/\s]+/p\d+)#(\d+)$")
REASONS = ("not_found", "not_reported", "only_in_figure", "other_measure_only", "unclear")
OPS = ("value", "difference", "extreme", "filter", "count", "list", "trend")


@dataclass
class Rec:
    ref: str
    paper: str
    obj: str
    value: Decimal
    shown: str
    start: int
    end: int
    part: str = "value"
    unit: str = ""
    row: str = ""
    col: str = ""
    label: str = ""
    texts: list[str] = field(default_factory=list)
    group: str = ""
    head: str = ""
    marks: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    caption: str = ""
    loose: bool = False               # from a broken row: the column is the model's reading, not the reader's

    def say(self) -> str:
        where = f"{self.label}; {self.head}" if self.row else "stated in the text"
        extra = (f"; group {self.group}" if self.group else "") + (f"; note: {' / '.join(self.notes)}" if self.notes else "")
        part = "" if self.part == "value" else f" ({self.part})"
        warn = "; FROM A BROKEN ROW, column not vouched for" if self.loose else ""
        return f"{self.shown}{self.unit if self.unit == '%' else ''}{part} [{where}{extra}{warn}; {self.ref}]"


def real_reason(x: Any) -> bool:
    """A reason is a phrase, not a placeholder: at least three words."""
    return len(re.findall(r"[^\W\d_]{2,}|\d+", str(x or ""))) >= 3


def named_in(text: str, name: Any) -> bool:
    """`name` stands in `text` as a whole name (not as a part of a longer word or hyphenated name)."""
    name = str(name or "").strip()
    return bool(name) and re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", text, re.I) is not None


def question_numbers(question: str) -> set[str]:
    return {x.replace(",", "").replace("−", "-").lstrip("+") for x in NUMBER.findall(question)}


def _row_rec(t: Table, r, ci: int, part: str = "value") -> Rec | str:
    c = r.cells[ci]
    if c.value is None:
        return f"{t.id}/{r.id}c{ci + 1} holds no number"
    if part not in ("value", "spread", "low", "high"):
        return f"unknown part {part!r} (value, spread, low or high)"
    v = {"value": c.value.value, "spread": c.value.spread, "low": c.value.low, "high": c.value.high}[part]
    if v is None:
        return f"{t.id}/{r.id}c{ci + 1} has no {part}"
    marks = [m for x in r.cells for m in x.marks if x.value is None] + list(c.marks)
    whole = part != "value"                       # a part of the cell: the evidence is the cell, not the main number
    return Rec(f"{t.id}/{r.id}c{ci + 1}" + ("" if part == "value" else f":{part}"), t.paper, t.id, v,
               c.value.shown if part == "value" else str(v), c.start if whole else c.value.start,
               c.end if whole else c.value.end, part, c.value.unit, r.id, f"c{ci + 1}", " | ".join(r.texts()),
               r.texts(), r.group, t.head(ci), marks, [n.text for n in t.notes if n.mark in marks], t.caption)


def resolve(kit: Toolkit, ref: Any) -> Rec | str:
    ref = str(ref).strip()
    m = CELL_REF.match(ref)
    if m:
        got = kit.obj(m.group(1))
        if got is None or not isinstance(got[1], Table):
            return f"no table {m.group(1)}"
        t = got[1]
        r = next((x for x in t.rows if x.id == m.group(2)), None)
        ci = int(m.group(3)[1:]) - 1
        if r is None or not 0 <= ci < len(t.header):
            return f"no cell {ref}"
        if r.broken:
            return (f"row {r.id} of {t.id} is broken ({r.broken}); point at one of its cells as written with "
                    f"{t.id}/{r.id}x<position> (the result will be qualified)")
        if r.cells[ci].unread:
            return f"cell {ref} is unread ({r.cells[ci].text!r}); it cannot be used as a value"
        return _row_rec(t, r, ci, m.group(4) or "value")
    m = LOOSE_REF.match(ref)
    if m:
        got = kit.obj(m.group(1))
        if got is None or not isinstance(got[1], Table):
            return f"no table {m.group(1)}"
        t = got[1]
        r = next((x for x in t.rows if x.id == m.group(2)), None)
        k = int(m.group(3))
        if r is None or not r.broken:
            return f"{ref}: the x form is only for cells of a broken row"
        if not 1 <= k <= len(r.cells) or r.cells[k - 1].value is None:
            return f"{ref}: the row has {len(r.cells)} cells as written; cell {k} holds no single number"
        c = r.cells[k - 1]
        return Rec(ref, t.paper, t.id, c.value.value, c.value.shown, c.value.start, c.value.end, unit=c.value.unit, row=r.id,
                   label=" | ".join(r.texts()), texts=r.texts(), group=r.group, head=f"cell {k} of a broken row", caption=t.caption,
                   loose=True)
    m = NUM_REF.match(ref)
    if m:
        got = kit.obj(m.group(1))
        if got is None or not isinstance(got[1], Para):
            return f"no paragraph {m.group(1)}"
        p, k = got[1], int(m.group(2))
        if not 1 <= k <= len(p.numbers):
            return f"{m.group(1)} has {len(p.numbers)} numbers; there is no #{k}"
        v = p.numbers[k - 1]
        return Rec(ref, p.paper, p.id, v.value, v.shown, v.start, v.end, unit=v.unit)
    return f"{ref!r} is not a cell (P4/T2/r3c2), a cell of a broken row (P4/T2/r4x3) or a number in a paragraph (P4/p17#2)"


def expand(kit: Toolkit, sel: dict) -> tuple[list[Rec], list[dict], list[dict], list[str]]:
    """A column selection -> (values, rows set aside with a reason, unresolved rows, errors)."""
    got = kit.obj(str(sel.get("table", "")))
    if got is None or not isinstance(got[1], Table):
        return [], [], [], [f"no table {sel.get('table')!r}"]
    t = got[1]
    m = re.match(r"^c(\d+)$", str(sel.get("column", "")))
    if not m or not 0 < int(m.group(1)) <= len(t.header):
        return [], [], [], [f"{t.id} has no column {sel.get('column')!r} (columns: {', '.join(t.columns)})"]
    ci = int(m.group(1)) - 1
    part = str(sel.get("part", "value"))
    rows, exc, unk = sel.get("rows", "all"), sel.get("except") or {}, sel.get("unknown") or {}
    if not isinstance(exc, dict) or not isinstance(unk, dict) or not (rows == "all" or isinstance(rows, list)):
        return [], [], [], ['"except" and "unknown" are objects {row id: reason}; "rows" is "all"']
    ids = {r.id for r in t.rows}
    errors = [f"{t.id} has no row {x!r}" for x in [*(rows if isinstance(rows, list) else []), *exc, *unk] if x not in ids]
    errors += [f"row {k}: the reason {str(v)!r} says nothing; give a reason taken from the source" for k, v in {**exc, **unk}.items()
               if not real_reason(v)]
    recs, aside, open_ = [], [], []
    for r in t.rows:
        if isinstance(rows, list) and r.id not in rows:
            continue
        label = " | ".join(r.texts())
        bad = "broken row" if r.broken else "unread cell" if r.cells[ci].unread else ""
        if bad and r.id in exc:
            errors.append(f"row {r.id} is a {bad}: it cannot be set aside by choice (it stays an unresolved candidate; "
                          f"code sets it aside only if its numbers cannot change the result)")
        if r.broken:
            nums = [c.value.shown for c in r.cells if c.value] + [x for c in r.cells if c.unread for x in NUMBER.findall(c.text)]
            open_.append({"row": f"{t.id}/{r.id}", "label": label, "why": f"broken row ({r.broken})", "numbers": nums, "raw": r.raw.strip()[:200]})
        elif r.cells[ci].unread:
            open_.append({"row": f"{t.id}/{r.id}", "label": label, "why": f"unread cell {r.cells[ci].text!r}",
                          "numbers": NUMBER.findall(r.cells[ci].text), "raw": r.raw.strip()[:200]})
        elif r.id in exc:
            aside.append({"row": f"{t.id}/{r.id}", "label": label, "why": str(exc[r.id]), "by": "model"})
        elif r.cells[ci].blank:
            aside.append({"row": f"{t.id}/{r.id}", "label": label, "why": "the paper leaves this cell empty", "by": "code"})
        elif r.cells[ci].value is None:
            aside.append({"row": f"{t.id}/{r.id}", "label": label, "why": "no number in this column", "by": "code"})
        elif r.id in unk:
            open_.append({"row": f"{t.id}/{r.id}", "label": label, "why": f"not established: {unk[r.id]}",
                          "numbers": [r.cells[ci].value.shown], "raw": r.raw.strip()[:200]})
        else:
            rec = _row_rec(t, r, ci, part)
            (recs.append(rec) if isinstance(rec, Rec) else errors.append(rec))
    return recs, aside, open_, errors


def _hw(head: str) -> set[str]:
    return set(re.findall(r"[a-z0-9@+.\-]+", head.lower()))


def kind_of(r: Rec) -> tuple:
    """What must be equal for two values to be comparable: unit, cut-off marks such as @k (from the column header;
    when the header has none, from the table caption), short bracketed units of the header such as (ms) or (%), and the
    part of the cell. A longer bracket ("(pilot, top 100)") is a condition, not a unit, and is not compared here."""
    cut = set(re.findall(r"@\d+", r.head)) or set(re.findall(r"@\d+", r.caption))
    return (r.unit, tuple(sorted(cut)), tuple(sorted(set(re.findall(r"\(([^)\s,;]{1,6})\)", r.head)))), r.part)


def comparable(recs: list[Rec]) -> bool:
    """Cells must agree in kind. A number stated in a sentence carries no header: only its unit is compared."""
    cells = [r for r in recs if r.row and not r.loose]
    if len({kind_of(r) for r in cells}) > 1:
        return False
    return len({r.unit for r in recs if not r.row and r.unit} | {r.unit for r in cells if r.unit}) <= 1


def headers_differ(recs: list[Rec]) -> bool:
    """Two cells whose column headers say different things (neither header is the other plus a group name)."""
    heads = [_hw(r.head) for r in recs if r.row and not r.loose]
    return any(not (a <= b or b <= a) for i, a in enumerate(heads) for b in heads[i + 1:])


def _fmt(d: Decimal, like: list[Rec]) -> str:
    places = max((-r.value.as_tuple().exponent for r in like), default=0)
    return f"{d:.{max(0, places)}f}"


def others(kit: Toolkit, recs: list[Rec], papers: list[str] | None, tables: list[str] | None) -> list[Rec]:
    """Other cells that may report the same thing: a row whose text cells are the same as the pointed-at row's (or
    contain them, or are contained in them) under a column whose header says the same (or more, or less: "nDCG@5"
    matches "Set A > nDCG@5", not "Set B > nDCG@5")."""
    have = {r.ref.split(":")[0] for r in recs}
    out: list[Rec] = []
    for r in recs:
        if not r.row or r.loose:
            continue
        want, hw = {x.lower() for x in r.texts}, _hw(r.head)
        for pid, doc in kit.docs.items():
            if (kit.only and pid not in kit.only) or (papers and pid not in papers):
                continue
            for t in doc.tables():
                if tables and t.id not in tables:
                    continue
                cols = [i for i in range(len(t.header)) if _hw(t.head(i)) and (_hw(t.head(i)) <= hw or hw <= _hw(t.head(i)))]
                if not cols:
                    continue
                for row in t.rows:
                    got = {x.lower() for x in row.texts()}
                    if row.broken or not got or not (got <= want or want <= got):
                        continue
                    for ci in cols:
                        ref = f"{t.id}/{row.id}c{ci + 1}"
                        if ref not in have and row.cells[ci].value is not None:
                            rec = _row_rec(t, row, ci, r.part)
                            if isinstance(rec, Rec):
                                have.add(ref)
                                out.append(rec)
    return out


def same_topic_tables(kit: Toolkit, recs: list[Rec], question: str, papers: list[str] | None, used: set[str]) -> list[str]:
    """Other tables that speak about the same thing as the selected columns: they hold every word of the selected
    column's header and caption that also stands in the question (at least one such word)."""
    qw = _hw(question)
    out: list[str] = []
    for r in recs:
        anchor = {w for w in _hw(r.head + " " + r.caption) if w in qw and re.search(r"[a-z]", w) and len(w) > 2}
        if not anchor:
            continue
        for oid, pid, kind, _ws, _n in kit.index.units:
            if kind != "table" or oid in used or oid in out or (kit.only and pid not in kit.only) or (papers and pid not in papers):
                continue
            if anchor <= _hw(kit.index.texts[oid]):
                out.append(oid)
    return out


def compute(kit: Toolkit, spec: dict[str, Any], question: str) -> dict[str, Any]:
    op = spec.get("op")
    checks: list[dict[str, Any]] = []

    def ob(name: str, ok: bool, detail: str = "") -> bool:
        checks.append({"check": name, "ok": bool(ok), "detail": "" if ok else detail})
        return bool(ok)

    def fail(msg: str = "") -> dict[str, Any]:
        bad = [c for c in checks if not c["ok"]]
        return {"status": "failed", "op": op, "checks": checks, "sentence": "",
                "problems": [f"{c['check']}: {c['detail']}" for c in bad] + ([msg] if msg else [])}

    if op not in OPS:
        return fail(f"unknown op {op!r}; use one of {', '.join(OPS)}")
    recs, aside, open_, errors = [], [], [], []
    select = spec.get("select") or []
    if not isinstance(select, list) or not isinstance(spec.get("refs") or [], list):
        return fail('"select" and "refs" are lists')
    for sel in select:
        if not isinstance(sel, dict):
            errors.append("each entry of select is an object with table, column, rows")
            continue
        a, b, c, e = expand(kit, sel)
        recs, aside, open_, errors = recs + a, aside + b, open_ + c, errors + e
        if sel.get("rows", "all") != "all":
            ob("whole column", False, f"{sel.get('table')}: rows must be \"all\" (set rows aside under \"except\" with a reason); "
                                      f"to compare a few named values, point at them under \"refs\"")
    seen_ref: set[str] = set()
    recs = [r for r in recs if not (r.ref in seen_ref or seen_ref.add(r.ref))]          # one column given twice counts once
    named: list[Rec] = []
    for ref in spec.get("refs") or []:
        r = resolve(kit, ref)
        if isinstance(r, Rec) and r.ref not in {x.ref for x in named}:
            named.append(r)
        elif not isinstance(r, Rec):
            errors.append(r)
    if not ob("ids exist", not errors, "; ".join(errors)):
        return fail()
    every = recs + named
    if not ob("something to compute on", bool(every), "no value was pointed at"):
        return fail()
    unseen = sorted({r.obj for r in every} - kit.seen)
    ob("evidence was read", not unseen, f"read these before using them: {', '.join(unseen)}")
    # ---- scope
    scope = spec.get("scope")
    if isinstance(scope, dict) and scope.get("papers") == "all":
        scope = "all"
    s_papers = [str(x) for x in scope.get("papers") or []] if isinstance(scope, dict) and isinstance(scope.get("papers") or [], list) else None
    s_tables = [str(x) for x in scope.get("tables") or []] if isinstance(scope, dict) and isinstance(scope.get("tables") or [], list) else None
    if not ob("scope is declared", scope == "all" or bool(s_papers or s_tables),
              'give "scope": "all" or {"papers": ["P4"]} or {"tables": ["P4/T2"]}'):
        return fail()
    if s_tables:
        out_ = sorted({r.ref for r in every if r.obj not in s_tables})
        ob("inside the scope", not out_, f"outside the declared tables: {', '.join(out_)}")
        s_papers = sorted({x.split("/")[0] for x in s_tables})
    elif s_papers:
        out_ = sorted({r.ref for r in every if r.paper not in s_papers})
        ob("inside the scope", not out_, f"outside the declared papers: {', '.join(out_)}")
    asked = set(re.findall(r"\bTable\s+(\d+)", question))
    if asked:
        used_t = {r.obj for r in every if "/T" in r.obj}
        wrong = sorted(t for t in used_t if (kit.obj(t)[1].number or "?") not in asked)
        ob("the table the question names", not wrong and bool(used_t),
           f"the question names Table {', '.join(sorted(asked))}; these are other tables: {', '.join(wrong) or 'none used'}")
    titled = kit.index.titled(question)
    if titled:
        outside = sorted({r.paper for r in every} - set(titled))
        ob("the paper the question names", not outside or real_reason(spec.get("why_outside")),
           f"the question names {', '.join(titled)} by title; evidence from {', '.join(outside)} needs \"why_outside\": a reason")
    # how far the sweeps for second reports and left-out tables reach: the named scope, else everything
    reach_p = s_papers if (titled or asked) else None
    reach_t = s_tables if asked else None
    # ---- comparable
    if len(every) > 1:
        ob("values are comparable", comparable(every),
           "they differ in unit, cut-off mark (@k) or cell part: "
           + "; ".join(sorted({f"{r.ref}: unit {r.unit or '-'}, header {r.head!r}, part {r.part}" for r in every}))[:600])
        if op in ("difference", "extreme") and named and headers_differ(named):
            ob("columns with different headers", real_reason(spec.get("same_measure")),
               "the pointed-at columns have different headers (" + " / ".join(sorted({r.head for r in named if r.row}))[:200]
               + "); if they hold the same measure, say why under \"same_measure\"; if not, they cannot be compared")
    # ---- second reports of every pointed-at cell
    dismissed = spec.get("others") or {}
    if not isinstance(dismissed, dict):
        return fail('"others" is an object {cell id: reason}')
    noted: list[Rec] = []
    if named:
        more = others(kit, named, reach_p, reach_t)
        pending = [m_ for m_ in more if not real_reason(dismissed.get(m_.ref))]
        noted = [m_ for m_ in more if real_reason(dismissed.get(m_.ref))]
        ob("other reports of the same thing", not pending,
           "the same row label under the same column header stands elsewhere; add each to refs or dismiss it under "
           "\"others\" with a reason (three words or more): " + " ;; ".join(m_.say() for m_ in pending[:8])
           + (f" ... and {len(pending) - 8} more" if len(pending) > 8 else ""))
    result: dict[str, Any] = {"op": op, "set_aside": aside, "unresolved": open_,
                              "dismissed": [{"ref": m_.ref, "said": m_.say(), "why": str(dismissed[m_.ref])} for m_ in noted]}
    note_others = ("" if not noted else " Other reports set aside: "
                   + "; ".join(f"{m_.say()} ({dismissed[m_.ref]})" for m_ in noted[:6]) + ".")
    # ---- whole columns: was a table left out?
    if recs:
        said = spec.get("considered") or {}
        if not isinstance(said, dict):
            return fail('"considered" is an object {table id: reason}')
        more_t = same_topic_tables(kit, recs, question, reach_p, {r.obj for r in recs}) if not reach_t else []
        pending_t = [t for t in more_t if not real_reason(said.get(t))]
        result["also_about_this"] = [{"table": t, "why_not": str(said.get(t, ""))} for t in more_t]
        if not (titled or asked) or (s_papers and len(s_papers) > 1):
            ob("no table is left out", not pending_t,
               "these tables hold the same words as the selected column and the question; add their column to select or "
               "dismiss each under \"considered\" with a reason: " + ", ".join(pending_t[:12]))
    loose = any(r.loose for r in every)

    def settle(matter) -> list[dict]:
        """Unresolved rows that could change the result (the others are proven irrelevant by their own numbers)."""
        left = []
        for u in open_:
            nums = [dec(x) for x in u["numbers"]]
            if not nums or any(n is not None and matter(n) for n in nums):
                left.append(u)
            else:
                u["proof"] = "none of its numbers can change the result"
        return left

    def tail(left: list[dict], word: str) -> str:
        return ((f". Set aside: {'; '.join(a['row'].rsplit('/', 1)[1] + ' ' + a['label'] + ' (' + a['why'] + ')' for a in aside)}" if aside else "")
                + (f". Not resolved, {word}: {'; '.join(u['row'] + ' ' + u.get('label', '') + ' (' + u['why'] + ')' for u in left)}" if left else ""))

    if op == "value":
        if not ob("no selection for a single value", not recs, "point at the value under \"refs\""):
            return fail()
        if any(not c["ok"] for c in checks):
            return fail()
        distinct = sorted({r.value for r in named})
        base = {**result, "checks": checks, "names": list(dict.fromkeys(r.label for r in named)), "used": [asdict(r) for r in named]}
        if len(distinct) == 1:
            agree = f" (stated {len(named)} times, all agree)" if len(named) > 1 else ""
            return {**base, "status": "qualified" if loose else "ok", "values": [named[0].shown], "sentence": f"{named[0].say()}{agree}.{note_others}"}
        return {**base, "status": "several", "values": [r.shown for r in named],
                "sentence": "Several different values are reported: " + "; ".join(r.say() for r in named) + "." + note_others}
    if op == "difference":
        if not ob("two values", len(named) == 2 and not recs, "difference takes exactly two refs: [a, b] gives a - b"):
            return fail()
        if any(not c["ok"] for c in checks):
            return fail()
        d = named[0].value - named[1].value
        if spec.get("abs") is True:
            d = abs(d)
        shown = _fmt(d, named)
        return {**result, "status": "qualified" if loose else "ok", "checks": checks, "values": [shown], "names": [],
                "used": [asdict(r) for r in named],
                "sentence": f"{shown} = {named[0].say()} - {named[1].say()}" + (" (absolute)" if spec.get("abs") is True else "") + "." + note_others}
    if op == "extreme":
        direction = spec.get("direction")
        try:
            pos = int(spec.get("position", 1) or 1)
        except (TypeError, ValueError):
            pos = 0
        if not ob("direction and position", direction in ("max", "min") and pos >= 1, 'give "direction": "max" or "min" and "position": 1, 2, ...'):
            return fail()
        if named and not recs:                                # named candidates: the question must name each
            ob("two or more named candidates", len(named) >= 2, "a comparison of named values needs at least two refs")
            alias = [a for a in spec.get("alias") or [] if isinstance(a, dict)] if isinstance(spec.get("alias") or [], list) else []
            shared = set.intersection(*[{x.lower() for x in r.texts} for r in named]) if len(named) > 1 else set()
            for r in named:
                own = [x for x in r.texts if len(x) > 1 and x.lower() not in shared]
                hit = any(named_in(question, x) for x in own)
                for a in alias:
                    if (not hit and str(a.get("label", "")).lower() in {x.lower() for x in own} and named_in(question, a.get("name"))
                            and str(a.get("evidence", "")) in kit.seen and _quoted(kit, a.get("evidence"), a.get("quote"), [a.get("name"), a.get("label")])):
                        hit = True
                ob(f"candidate {r.ref} is named by the question", hit,
                   f"row label {r.label!r} does not stand in the question; use whole columns (select), or give \"alias\": "
                   f"[{{name (as in the question), label (as in the table), evidence (a read paragraph), quote (holds both)}}]")
        elif named:
            ob("one kind of candidates", False, "use either select (whole columns) or refs (named values), not both")
        cands = recs or named
        if any(not c["ok"] for c in checks):
            return fail()
        order = sorted(cands, key=lambda r: r.value, reverse=direction == "max")
        if not ob("enough candidates", len(order) >= pos, f"{len(order)} candidates, position {pos} asked"):
            return fail()
        win = order[pos - 1]
        tied = [r for r in order if r.value == win.value]
        left = settle((lambda n: n >= win.value) if direction == "max" else (lambda n: n <= win.value))
        word = {1: "highest", 2: "second-highest", 3: "third-highest"}.get(pos, f"{pos}th-highest") if direction == "max" \
            else {1: "lowest", 2: "second-lowest"}.get(pos, f"{pos}th-lowest")
        status = "tie" if len(tied) > 1 else "qualified" if (left or loose) else "ok"
        sent = ((f"Tie at position {pos} of {len(cands)} candidates: " if len(tied) > 1 else f"{word.capitalize()} of {len(cands)} candidates: ")
                + " and ".join(r.say() for r in tied)
                + (f". Next: {order[pos].say()}" if len(order) > pos and len(tied) == 1 else "") + tail(left, "could change the result") + "." + note_others)
        return {**result, "status": status, "qualified": bool(left or loose), "checks": checks, "values": [r.shown for r in tied],
                "names": [r.label for r in tied], "used": [asdict(r) for r in tied], "considered": [asdict(r) for r in order],
                "candidates": len(cands), "whole_columns": bool(recs), "could_change": left, "sentence": sent}
    # filter / count / list / trend
    if not ob("whole columns", bool(recs) and not named, f"{op} works on select (whole columns)"):
        return fail()
    if op == "trend":
        by_col = re.match(r"^c(\d+)$", str(spec.get("by", "")))
        tabs = {r.obj for r in recs}
        if not ob("one column along another", len(tabs) == 1 and len(select) == 1 and by_col is not None,
                  'trend takes one select (one column of one table) and "by": the column id that holds the steps'):
            return fail()
        t = kit.obj(next(iter(tabs)))[1]
        xi = int(by_col.group(1)) - 1
        steps = []
        for r in recs:
            row = next(x for x in t.rows if x.id == r.row)
            xv = row.cells[xi].value if 0 <= xi < len(row.cells) else None
            if xv is None:
                aside.append({"row": f"{t.id}/{r.row}", "label": r.label, "why": f"no number in the step column c{xi + 1}", "by": "code"})
            else:
                steps.append((xv.value, xv.shown, r))
        if not ob("three or more steps", len(steps) >= 3, f"only {len(steps)} rows have a number in column c{xi + 1}"):
            return fail()
        if any(not c["ok"] for c in checks):
            return fail()
        steps.sort(key=lambda x: x[0])
        ys = [r.value for _x, _s, r in steps]
        ups = [b > a for a, b in zip(ys, ys[1:], strict=False)]
        downs = [b < a for a, b in zip(ys, ys[1:], strict=False)]
        top, low = ys.index(max(ys)), ys.index(min(ys))
        if all(ups):
            word = "rising"
        elif all(downs):
            word = "falling"
        elif not any(ups) and not any(downs):
            word = "flat"
        elif all(ups[:top]) and all(downs[top:]) and 0 < top < len(ys) - 1:
            word = "peak"
        elif all(downs[:low]) and all(ups[low:]) and 0 < low < len(ys) - 1:
            word = "dip"
        else:
            word = "mixed"
        left = settle(lambda n: True)
        detail = {"rising": "rises at every step", "falling": "falls at every step", "flat": "does not change",
                  "peak": f"rises up to {steps[top][1]}, then falls", "dip": f"falls down to {steps[low][1]}, then rises",
                  "mixed": "goes up and down"}[word]
        return {**result, "status": "qualified" if left else "ok", "checks": checks, "values": [r.shown for _x, _s, r in steps],
                "names": [word], "direction": word, "steps": [s_ for _x, s_, _r in steps], "used": [asdict(r) for _x, _s, r in steps],
                "considered": [asdict(r) for r in recs], "could_change": left,
                "sentence": f"Trend along {t.head(xi)}: {word} ({detail}): " + "; ".join(f"{s_} -> {r.shown}" for _x, s_, r in steps)
                            + f" [{recs[0].head}; {t.id}]" + tail(left, "could change the picture") + "."}
    if op == "list":
        if any(not c["ok"] for c in checks):
            return fail()
        left = settle(lambda n: True)
        return {**result, "status": "qualified" if left else "ok", "checks": checks, "values": [], "names": [r.label for r in recs],
                "used": [asdict(r) for r in recs], "considered": [asdict(r) for r in recs], "could_change": left,
                "sentence": f"{len(recs)} rows have a value: " + "; ".join(r.say() for r in recs) + tail(left, "could belong") + "."}
    bound = spec.get("bound") if isinstance(spec.get("bound"), dict) else {}
    sign, num = bound.get("op"), str(bound.get("number", "")).strip()
    limit = dec(num) if num else None
    if op == "filter" or bound:
        if not ob("bound", sign in (">=", ">", "<=", "<") and limit is not None, 'give "bound": {"op": ">=", "number": "<as in the question>"}'):
            return fail()
        ob("the bound is a number of the question", num.replace(",", "").lstrip("+") in question_numbers(question),
           f"{num!r} is not one of the numbers in the question ({', '.join(sorted(question_numbers(question))) or 'none'})")
    if any(not c["ok"] for c in checks):
        return fail()
    test = {">=": lambda v: v >= limit, ">": lambda v: v > limit, "<=": lambda v: v <= limit, "<": lambda v: v < limit}.get(sign, lambda v: True)
    keep = [r for r in recs if test(r.value)]
    left = settle(test)
    common = {**result, "status": "qualified" if left else "ok", "checks": checks, "names": [r.label for r in keep],
              "used": [asdict(r) for r in keep], "considered": [asdict(r) for r in recs], "could_change": left}
    if op == "count":
        return {**common, "values": [str(len(keep))],
                "sentence": f"{len(keep)} of {len(recs)} candidates" + (f" pass {sign} {num}" if bound else "") + tail(left, "could belong") + "."}
    return {**common, "values": [r.shown for r in keep],
            "sentence": (f"{len(keep)} of {len(recs)} candidates pass {sign} {num}: " + "; ".join(r.say() for r in keep) if keep
                         else f"None of the {len(recs)} candidates passes {sign} {num}") + tail(left, "could belong") + "."}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _quoted(kit: Toolkit, oid: Any, quote: Any, must: list[Any] | None = None) -> bool:
    got = kit.obj(str(oid or ""))
    if got is None or not quote or not isinstance(got[1], Para):
        return False
    q = _norm(str(quote))
    return q in _norm(got[1].text) and all(str(m_ or "").strip() and _norm(str(m_)) in q for m_ in must or [])


def points(kit: Toolkit, spec: dict[str, Any], question: str) -> dict[str, Any]:
    """A descriptive answer: each sentence carries the id of a paragraph that was shown and words copied from it.
    It quotes what a paper says; it is not a computation, and the result says so."""
    checks, used, said = [], [], []
    pts = spec.get("points") if isinstance(spec.get("points"), list) else []
    for i, p in enumerate(pts, 1):
        if not isinstance(p, dict):
            checks.append({"check": f"point {i}", "ok": False, "detail": "a point is {say, evidence, quote}"})
            continue
        oid, quote, say = str(p.get("evidence", "")), str(p.get("quote", "")), str(p.get("say", "")).strip()
        got = kit.obj(oid)
        para = got[1] if got and isinstance(got[1], Para) else None
        ok = para is not None and oid in kit.seen
        checks.append({"check": f"point {i} cites a paragraph that was read", "ok": ok,
                       "detail": "" if ok else f"{oid!r} must be a paragraph id (P4/p17) that was shown to you"})
        if not ok:
            continue
        long_enough = len(quote.split()) >= 4 and _norm(quote) in _norm(para.text)
        checks.append({"check": f"point {i} is quoted", "ok": long_enough,
                       "detail": "" if long_enough else f"the quote must be at least four words copied exactly from {oid}"})
        nums = {x.replace(",", "") for x in NUMBER.findall(say)}
        inq = {x.replace(",", "") for x in NUMBER.findall(quote)}
        checks.append({"check": f"point {i} adds no number", "ok": nums <= inq,
                       "detail": "" if nums <= inq else f"numbers not in the quote: {', '.join(sorted(nums - inq))}"})
        at = para.text.find(quote.strip())
        used.append({"ref": oid, "paper": para.paper, "start": para.start + at if at >= 0 else para.start,
                     "end": para.start + at + len(quote.strip()) if at >= 0 else para.end, "quote": quote})
        said.append(say)
    if not pts:
        checks.append({"check": "points", "ok": False, "detail": "give at least one point with say, evidence and quote"})
    bad = [c for c in checks if not c["ok"]]
    if bad:
        return {"status": "failed", "op": "points", "checks": checks, "sentence": "", "problems": [f"{c['check']}: {c['detail']}" for c in bad]}
    return {"status": "ok", "op": "points", "quoted_not_computed": True, "checks": checks, "values": [], "names": [], "used": used,
            "sentence": " ".join(said)}


def absent(kit: Toolkit, spec: dict[str, Any], question: str, last: bool = False) -> dict[str, Any]:
    """A bounded "nothing". Code checks that the model looked where the names of the question stand: every object
    that holds all the `terms` must have been read (when no object holds them all: the objects that hold the rarest
    term together with another one). On the last turn an answer that has not read them all is still taken, but says
    so (`bounded` false): "not searched" stays visible and is never reported as "absent"."""
    reason = spec.get("reason")
    checks: list[dict[str, Any]] = []
    terms = [str(t).strip() for t in (spec.get("terms") if isinstance(spec.get("terms"), list) else []) if str(t).strip()]
    ok_terms = bool(terms) and all(named_in(question, t) and 2 <= len(t) <= 60 for t in terms)
    checks.append({"check": "reason", "ok": reason in REASONS, "detail": f"one of {', '.join(REASONS)}"})
    checks.append({"check": "terms are names from the question", "ok": ok_terms,
                   "detail": "give \"terms\": the names from the question that the missing value would stand next to, each copied exactly (a name, not a sentence)"})
    inspected = [str(x) for x in (spec.get("inspected") if isinstance(spec.get("inspected"), list) else []) if str(x) in kit.seen]
    scope = spec.get("scope")
    papers = [str(x) for x in scope.get("papers")] if isinstance(scope, dict) and isinstance(scope.get("papers"), list) else None
    must: list[str] = []
    unread: list[str] = []
    per_term: dict[str, int] = {}
    if ok_terms and reason in REASONS:
        where = papers or kit.only
        hold = {t: [x for v in kit.index.find(t, where).values() for x in v] for t in terms}
        titles = {t: any(t.lower() in kit.docs[p].title.lower() for p in kit.docs if not where or p in where) for t in terms}
        per_term = {t: len(hold[t]) + (1 if titles[t] else 0) for t in terms}
        nowhere = [t for t, n in per_term.items() if n == 0]
        if reason == "not_found":
            checks.append({"check": "not_found means a name stands nowhere", "ok": bool(nowhere),
                           "detail": f"every term stands somewhere ({per_term}); use not_reported or another reason"})
        else:
            checks.append({"check": "every term stands somewhere", "ok": not nowhere,
                           "detail": f"these stand nowhere: {', '.join(nowhere)}; that is \"not_found\", or the term is misspelt"})
            must = kit.holders(terms, where)
            if not must and not nowhere:                     # the names never stand together: read where the rarest one stands
                rare = min(terms, key=lambda t: len(hold[t]) or 10 ** 6)
                rest = {x for t in terms if t != rare for x in hold[t]}
                must = [x for x in hold[rare] if x in rest] or hold[rare][:10]
            unread = [x for x in must if x not in kit.seen]
            if not last:
                checks.append({"check": "the objects where the terms stand were read", "ok": not unread,
                               "detail": f"read these first ({len(unread)} of {len(must)}): {', '.join(unread[:12])}"})
    if reason == "only_in_figure":
        figs = [x for x in inspected if kit.obj(x) and isinstance(kit.obj(x)[1], Figure)]
        checks.append({"check": "the figure is named and was read", "ok": bool(figs), "detail": "read the figure and put its id under inspected"})
    closest = []
    for ref in spec.get("closest") if isinstance(spec.get("closest"), list) else []:
        r = resolve(kit, ref)
        if isinstance(r, Rec):
            closest.append(asdict(r))
    say = re.sub(r"\b(Tables?|Figures?|Fig\.|Sections?)\s+\d+(\.\d+)*", " ", str(spec.get("say", "")).strip())
    extra = {x.replace(",", "") for x in NUMBER.findall(say)} - question_numbers(question) - {str(c["shown"]).replace(",", "") for c in closest}
    checks.append({"check": "the explanation adds no number", "ok": not extra,
                   "detail": f"numbers that are neither in the question nor a pointed-at closest value: {', '.join(sorted(extra))}"})
    bad = [c for c in checks if not c["ok"]]
    if bad:
        return {"status": "failed", "op": "none", "checks": checks, "sentence": "", "problems": [f"{c['check']}: {c['detail']}" for c in bad]}
    where_s = f"in {', '.join(papers)}" if papers else "in the corpus"
    if reason == "not_found":
        bound = f"Looked {where_s}: {', '.join(repr(t) for t, n in per_term.items() if n == 0)} stands in no object."
    else:
        bound = (f"Looked {where_s} for {', '.join(repr(t) for t in terms)}: {len(must)} object(s) had to be read; "
                 + ("all were read." if not unread else f"{len(unread)} of them were NOT read ({', '.join(unread[:6])}), so this is not a complete search."))
    lead = {"not_found": "Not found: a name in the question stands nowhere", "not_reported": "Not reported",
            "only_in_figure": "Only shown in a figure, whose values cannot be read", "other_measure_only": "Not reported for the asked measure or condition",
            "unclear": "Cannot be established from what the papers say"}[reason]
    text = str(spec.get("say", "")).strip()
    near = (" Closest: " + "; ".join(Rec(**c).say() for c in closest)) if closest else ""
    return {"status": "none", "op": "none", "reason": reason, "bounded": not unread, "checks": checks, "values": [], "names": [],
            "used": [], "closest": closest, "holders": must, "unread_holders": unread, "terms": per_term, "inspected": inspected,
            "sentence": f"{lead}. {text + ' ' if text else ''}{bound}{near}"}
