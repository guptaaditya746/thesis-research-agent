"""Open columns from the papers (docs/design/evqa-protocol.md, layer 3), run after Find, before Extract.

    cols = run(spec, hits, domain, cfg)          # Columns: the Spec's columns + the ones found in the papers

The model reads only the table headers, the table captions and the setup passages (Find role "context") of the found
papers, and names every setting that changes the reported numbers and that the question's columns do not cover (e.g.
a stage of an event, a configuration, a subgroup). So a value reported under another setting is seen as different
even when the question never names that setting.

Code checks per proposed column: snake_case key not already used; type name|number|ordered; the quote is in the
named found paper (anchor tolerance). At most MAX_NEW columns are kept. A column that fails is dropped (the audit
keeps it with the reason). No column is a fixed one: every value is shown.
"""
from __future__ import annotations

import json
import logging
import re

import dspy
from pydantic import BaseModel

from evqa import corpus
from evqa.contracts import Columns, Dimension, FindHit, Row, RunConfig, Spec
from evqa.extract import anchor
from evqa.llm import service_failed

log = logging.getLogger(__name__)
PROMPT_VERSION = "read-paper-columns-v2"   # v2 (8 Dec 2026, overfitting fix 1): examples from crop, school and
#   materials studies (the v1 retrieval example's "pilot round / final round" mirrored practice p09, its medical one
#   used the guard's HbA1c); rules unchanged. v1 (8 Dec 2026, first version) was not committed: a copy is in
#   runs/evqa/prompts-before-overfit-fix1/ (git-ignored).
KEY = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")
TYPES = ("name", "number", "ordered")
MAX_NEW = 4
PAPER_CHARS = 1500
TOTAL_CHARS = 12000
CAPTION = re.compile(r"^\s*(?:\*\*)?(?:table|figure|fig\.)\s*\d", re.I)


class PaperColumn(BaseModel):
    key: str
    type: str = "name"
    question: str = ""
    why: str = ""
    paper: str = ""
    quote: str = ""


class ReadPaperColumns(dspy.Signature):
    """Name the settings that change the reported numbers in these papers and that the question's columns do not
    cover yet.

    Input: question; columns (JSON list of the question's columns {key, type, value}); papers (per paper: its id,
    table captions, table header lines and setup passages).
    Output columns, each {key, type, question, why, paper, quote}:
    - key: a short snake_case name in your own words, not one of the given keys.
    - type: "name" (a category), "number" (one amount) or "ordered" (an amount results can be sorted by).
    - question: one short question about it; why: one line saying how it changes the numbers.
    - paper and quote: a paper id from the input and the words of that paper (a header, a caption or a setup
      sentence) that show the setting, copied exactly.
    Name only settings under which the papers report different numbers for the same subject and measure (a stage or
    round of an event, a configuration, a subgroup, a part of the material studied). Not the subjects, not the measure, not a column
    already given. Return [] when there is none.

    Examples:
    1) school: columns [{"key":"school_term","type":"ordered","value":""}], papers "P-a: **Table 2.** Reading score
       by class size | Class | up to 20 pupils | over 20 pupils |" -> [{"key":"class_size","type":"name","question":
       "Which class size?","why":"Scores are reported per class size.","paper":"P-a","quote":"Reading score by class
       size"}]
    2) crops: columns [{"key":"soil","type":"name","value":"clay"}], papers "P-b: | Variety | clay, early sowing |
       clay, late sowing |" -> [{"key":"sowing_date","type":"name","question":"Which sowing date?","why":"Yields are
       reported per sowing date.","paper":"P-b","quote":"clay, early sowing | clay, late sowing"}]
    3) nothing new: columns [{"key":"temperature","type":"ordered","value":""}], papers "P-c: **Table 1.** Strength
       at each temperature" -> []
    """
    question: str = dspy.InputField()
    columns: str = dspy.InputField(desc="JSON list of the question's columns")
    papers: str = dspy.InputField(desc="per paper: captions, table headers and setup passages")
    out: list[PaperColumn] = dspy.OutputField(desc="new columns; [] when none")


def excerpt(text: str, hits: list[FindHit], paper: str) -> str:
    """Captions, table header lines and setup passages of one paper, capped."""
    lines = text.splitlines()
    parts: list[str] = []
    for i, line in enumerate(lines):
        if CAPTION.match(line):
            parts.append(line.strip())
        elif line.lstrip().startswith("|") and (i == 0 or not lines[i - 1].lstrip().startswith("|")):
            parts.append(line.strip())                         # the first line of a table: its header
    parts += [p.text for h in hits if h.paper == paper for p in h.passages if p.role == "context"]
    return "\n".join(dict.fromkeys(parts))[:PAPER_CHARS]


def checked(drafts: list[PaperColumn], taken: set[str], texts: dict[str, str]) -> tuple[list[Dimension], list[dict]]:
    kept: list[Dimension] = []
    audit: list[dict] = []
    for d in drafts:
        why = ""
        if not KEY.fullmatch(d.key or "") or d.key in taken:
            why = "key is not new snake_case"
        elif d.type not in TYPES:
            why = f"type {d.type!r} is not one of {TYPES}"
        elif d.paper not in texts:
            why = f"paper {d.paper!r} is not a found paper"
        elif not d.quote.strip() or not anchor.spans(anchor.Index(texts[d.paper]), d.quote):
            why = "quote is not in the paper"
        elif len(kept) >= MAX_NEW:
            why = f"more than {MAX_NEW} new columns"
        audit.append({**d.model_dump(), "kept": not why, "why": why})
        if why:
            continue
        taken.add(d.key)
        kept.append(Dimension(key=d.key, question=d.question.strip() or f"Which {d.key.replace('_', ' ')}?",
                              why=d.why.strip() or "the papers report numbers per value", type=d.type,
                              source="paper", paper=d.paper, quote=""))
    return kept, audit


def run(spec: Spec, hits: list[FindHit], domain: str, cfg: RunConfig, lm: dspy.BaseLM | None = None,
        texts: dict[str, str] | None = None) -> Columns:
    """The question's columns plus the open columns read from the found papers (module doc)."""
    base = list(spec.dimensions)
    out = Columns(qid=spec.qid, columns=base)
    papers = sorted({h.paper for h in hits if h.screen != "no"})
    if not papers:
        return out
    texts = texts if texts is not None else corpus.papers(domain)
    texts = {p: texts[p] for p in papers if p in texts}
    shown = "\n\n".join(f"{p}:\n{excerpt(texts[p], hits, p)}" for p in texts)[:TOTAL_CHARS]
    if lm is None:
        from evqa.lm import make_lm
        lm = make_lm(cfg.llm_for("columns"))
    cols = json.dumps([{"key": d.key, "type": d.type, "value": d.fixed_value} for d in base])
    try:
        with dspy.context(lm=lm, adapter=dspy.JSONAdapter()):
            got = dspy.Predict(ReadPaperColumns)(question=spec.question, columns=cols, papers=shown)
        drafts = [d if isinstance(d, PaperColumn) else PaperColumn.model_validate(d) for d in got.out or []]
    except Exception as exc:   # noqa: BLE001 - an unreadable reply: no paper columns, noted
        if service_failed(exc):
            raise
        out.audit.append({"error": f"{type(exc).__name__}: {exc}"[:300]})
        return out
    new, audit = checked(drafts, {d.key for d in base} | set(spec.columns), texts)
    out.columns = base + new
    out.audit = audit
    return out


def with_columns(spec: Spec, cols: Columns | None) -> Spec:
    """The spec with every column of columns.json (the paper ones are open setting columns)."""
    if cols is None:
        return spec
    keys = [d.key for d in cols.columns if not d.fixed_value and d.kind == "setting"]
    return spec.model_copy(update={"dimensions": list(cols.columns), "columns": keys})


def prune(spec: Spec, rows: list[Row]) -> tuple[Spec, list[Row], list[str]]:
    """Drop the open setting columns that tell the rows nothing (code, after Extract): no kept row states a value,
    or 2+ kept rows all state the same value. Fixed columns (the question's own conditions), result columns and the
    spec's `by` column always stay. Returns (spec, rows, dropped keys); the rows are copies without those cells."""
    from evqa.answer import canon
    from evqa.extract.cells import refresh
    kept = [r for r in rows if not r.dropped and r.setting_set is not None]
    gone = []
    for d in spec.dimensions:
        if d.kind != "setting" or d.fixed_value or d.key == spec.by:
            continue
        vals = [s.value for r in kept for s in r.setting_set.settings if s.dimension == d.key]
        stated = [canon.value(d.type, v) for v in vals if v and v != canon.NOT_STATED]
        if not stated or (len(kept) >= 2 and len(stated) == len(kept) and len(set(stated)) == 1):
            gone.append(d.key)
    if not gone:
        return spec, rows, []
    dims = [d for d in spec.dimensions if d.key not in gone]
    spec = spec.model_copy(update={"dimensions": dims, "columns": [k for k in spec.columns if k not in gone]})
    out = []
    for r in rows:
        r = r.model_copy(deep=True)
        if r.setting_set is not None:
            r.setting_set = r.setting_set.model_copy(
                update={"settings": [s for s in r.setting_set.settings if s.dimension not in gone]})
            refresh(r, dims)
        out.append(r)
    return spec, out, gone
