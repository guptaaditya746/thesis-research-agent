"""Answer for list questions ("which studies tested X?", "which systems were evaluated on Z?"). Code only.

A row counts when it fits the spec exactly (checked quote, a spec subject or any subject when the question names
none, the measure when the question names one, every fixed column); the value need not be readable.
- The question names no subject: the answer is the set of subjects with a counting row (Answer.items), each with its
  papers.
- The question names a subject: the answer is the set of papers with a counting row.
Each paper comes with its rows, their quotes, and what the rows state (subject, measure, every open column). No
counting row -> not_reported.
"""
from __future__ import annotations

from evqa.answer import canon
from evqa.answer.core import (NOT_REPORTED, NOT_STATED, SUBJECT, cell, fits, kind_of, shown_columns,
                              with_conflicts)
from evqa.contracts import Answer, AnswerRow, PaperEntry, Row, Spec


def papers(spec: Spec, rows: list[Row]) -> Answer:
    used = [(i, r) for i, r in enumerate(rows) if fits(r, spec, need_number=False, index=i)]
    by_subject = not spec.subjects
    ans = Answer(qid=spec.qid, type="list", columns=[SUBJECT if by_subject else "paper"])
    what = " ".join(x for x in (", ".join(n.label for n in spec.subjects), spec.measure.label) if x) or "this"
    if not used:
        ans.not_reported, ans.sentence = True, NOT_REPORTED
        return ans
    by: dict[str, list[tuple[int, Row]]] = {}
    for i, r in used:
        by.setdefault(r.paper, []).append((i, r))
    keys = shown_columns(spec)
    for paper in sorted(by):
        got = by[paper]
        design: dict[str, list[str]] = {}
        for k in [SUBJECT, "measure", *keys]:
            seen = {(r.measure if k == "measure" else cell(r, k)) for _, r in got}
            seen.discard(NOT_STATED)
            if seen:
                design[k] = sorted(seen, key=lambda v: canon.sort_key(kind_of(k), v))
        quotes = list(dict.fromkeys(r.quote for _, r in got))
        ans.papers.append(PaperEntry(paper=paper, rows=[i for i, _ in got], quotes=quotes, design=design))
    if by_subject:
        names: dict[str, tuple[str, list[int], set[str]]] = {}
        for i, r in used:
            k = canon.plain(r.subject)
            label, idx, ps = names.setdefault(k, (r.subject.strip(), [], set()))
            idx.append(i)
            ps.add(r.paper)
        for _, (label, idx, ps) in sorted(names.items()):
            ans.items.append(label)
            ans.table.append(AnswerRow(cells={SUBJECT: label, "papers": ", ".join(sorted(ps))}, value="", unit="",
                                       rows=idx))
        listed = "; ".join(f"{label} [{', '.join(sorted(ps))}]" for label, _, ps in
                           (names[k] for k in sorted(names)))
        fixed = "; ".join(f"{d.key.replace('_', ' ')} {d.fixed_value}" for d in spec.fixed_dims())
        ans.sentence = f"{len(names)} subject(s) with results{' (' + fixed + ')' if fixed else ''}: {listed}."
    else:
        for p in ans.papers:
            ans.table.append(AnswerRow(cells={"paper": p.paper}, value="", unit="", rows=p.rows))
        n = len(ans.papers)
        ans.sentence = f"{n} paper{'s' if n != 1 else ''} report {what}: " + \
            "; ".join(p.paper for p in ans.papers) + "."
    return with_conflicts(ans, used)
