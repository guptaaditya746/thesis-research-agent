"""evqa/extract: quote check, sign rule, ambiguous anchors, merge, conflicts and off-spec rows, with a fake LM."""
from __future__ import annotations

import json

import pytest

from evqa import extract
from evqa.contracts import Dimension, FindHit, Name, Passage, RunConfig, Spec
from evqa.extract import anchor
from evqa.extract.core import spec_text
from evqa.norm import PP
from modelcall.dspy_lm import RecordedLM

PAPER = """# Zelnorin added to metformin

## Abstract

Adults with type 2 diabetes on metformin took Zelnorin. Zelnorin 20 mg gave a mean difference of -0.72 percentage points at week 12.

## 1. Results

At week 12, Zelnorin 10 mg lowered HbA1c by 0.57 percentage points versus placebo.

| Zelnorin dose | Time point | Mean difference vs placebo in HbA1c (percentage points) |
|---|---|---|
| 10 mg daily | week 12 | −0.57 |
| 20 mg daily | week 24 | −0.80 |

Zelnorin 20 mg gave a mean difference of -0.72 percentage points at week 12. At week 24, the 20 mg dose gave -0.85 percentage points.
Fasting plasma glucose fell by 1.1 mmol/L with Zelnorin 10 mg at week 12.
"""
START = PAPER.index("## 1. Results")
PASSAGE = Passage(start=START, end=len(PAPER), text=PAPER[START:])
SPEC = Spec(qid="Q-t", question="How much does zelnorin lower HbA1c?", type="lookup",
            subjects=[Name(label="zelnorin")], comparator=Name(label="placebo"),
            measure=Name(label="HbA1c change", synonyms=["change in HbA1c from baseline"]),
            columns=["amount", "time", "population"],
            dimensions=[Dimension(key="amount", question="?", why="w", type="number"),
                        Dimension(key="time", question="?", why="w", type="ordered"),
                        Dimension(key="population", question="?", why="w")])
GROUP = "adults with type 2 diabetes on metformin"
GROUP_QUOTE = "Adults with type 2 diabetes on metformin took Zelnorin."


def draft(raw, quote, dose="10 mg daily", time="week 12", subject="Zelnorin", measure="HbA1c", unit="percentage points",
          cell_quote=None):
    cq = cell_quote or quote
    return {"subject": subject, "comparator": "placebo", "measure": measure,
            "cells": [{"column": "amount", "value": dose, "quote": cq}, {"column": "time", "value": time, "quote": cq},
                      {"column": "population", "value": GROUP, "quote": GROUP_QUOTE}],
            "statistic": "mean difference vs placebo", "raw": raw, "unit": unit, "quote": quote}


def answer_for(prompt, drafts):
    """ExtractRows gets the drafts; the cell verifier supports every candidate."""
    if "candidates" in prompt and "verdicts" in prompt:
        ids = []
        for line in prompt.splitlines():
            if line.strip().startswith("[{") and '"id"' in line:
                ids = [c["id"] for c in json.loads(line.strip())]
                break
        return json.dumps({"verdicts": [{"id": i, "supported": True} for i in ids]})
    return json.dumps({"rows": drafts})


def run_with(drafts, seen=None):
    def ask(prompt):
        if seen is not None:
            seen.append(prompt)
        return answer_for(prompt, drafts)
    hit = FindHit(paper="P-t", screen="yes", passages=[PASSAGE])
    return extract.run(SPEC, [hit], "medical", RunConfig(), lm=RecordedLM("fake", ask), texts={"P-t": PAPER})


def test_quote_check_passes_and_sign_rule_makes_a_change_negative():
    seen = []
    rows = run_with([draft("lowered HbA1c by 0.57", "At week 12, Zelnorin 10 mg lowered HbA1c by 0.57 percentage "
                                                    "points versus placebo.")], seen)
    assert len(rows) == 1
    r = rows[0]
    assert r.quote_ok and r.std.value == "-0.57" and r.std.unit == PP and r.std.sign_basis == "change"
    assert r.raw == "lowered HbA1c by 0.57"               # the paper's wording is kept
    assert PAPER[r.quote_start:r.quote_end].startswith("At week 12, Zelnorin 10 mg")
    assert r.subject == "zelnorin" and r.measure == "HbA1c change"   # spec words
    assert "zelnorin" in seen[0] and "Adults with type 2 diabetes" in seen[0]   # spec + paper context in the prompt


def test_quote_not_in_paper_is_kept_but_flagged():
    rows = run_with([draft("-0.57", "Zelnorin 10 mg reduced HbA1c by -0.57 points in all patients.")])
    assert len(rows) == 1 and not rows[0].quote_ok and "not found" in rows[0].note and rows[0].std.value == "-0.57"


def test_quote_without_the_value_fails():
    rows = run_with([draft("-0.60", "| 10 mg daily | week 12 | −0.57 |")])
    assert not rows[0].quote_ok and "does not hold" in rows[0].note


def test_unicode_minus_in_paper_matches_ascii_quote():
    rows = run_with([draft("-0.80", "| 20 mg daily | week 24 | -0.80 |", dose="20 mg daily", time="week 24")])
    r = rows[0]
    assert r.quote_ok and r.std.value == "-0.80" and r.std.decimals == 2 and r.std.unit == PP
    assert PAPER[r.quote_start:r.quote_end] == "| 20 mg daily | week 24 | −0.80 |"


def test_ambiguous_anchor_picks_the_occurrence_inside_the_passage():
    q = "Zelnorin 20 mg gave a mean difference of -0.72 percentage points at week 12."
    assert len(anchor.spans(PAPER, q)) == 2
    rows = run_with([draft("-0.72", q, dose="20 mg")])
    r = rows[0]
    assert r.quote_ok and r.quote_start >= START and "found 2 times" in r.note


def test_table_row_and_sentence_with_the_same_value_merge():
    rows = run_with([draft("-0.57", "| 10 mg daily | week 12 | −0.57 |", dose="10 mg daily", time="week 12"),
                     draft("lowered HbA1c by 0.57", "At week 12, Zelnorin 10 mg lowered HbA1c by 0.57 percentage "
                                                    "points versus placebo.", dose="10 mg", time="week 12")])
    assert len(rows) == 1 and rows[0].quote_ok and len(rows[0].also) == 1
    cells = {s.dimension: s.value for s in rows[0].setting_set.settings}
    assert cells == {"amount": "10 mg daily", "time": "week 12", "population": GROUP}


def test_a_cell_whose_quote_does_not_hold_it_is_not_stated():
    rows = run_with([draft("-0.57", "| 10 mg daily | week 12 | −0.57 |", time="week 36")])
    cells = {s.dimension: (s.value, s.note) for s in rows[0].setting_set.settings}
    assert cells["time"] == ("not stated", "value is not copied from the quote") and cells["amount"][0] == "10 mg daily"


def test_different_values_for_the_same_key_are_both_kept():
    rows = run_with([draft("-0.80", "| 20 mg daily | week 24 | −0.80 |", dose="20 mg daily", time="week 24"),
                     draft("-0.85", "At week 24, the 20 mg dose gave -0.85 percentage points.", dose="20 mg daily",
                           time="week 24", cell_quote="| 20 mg daily | week 24 | −0.80 |")])
    assert sorted(r.std.value for r in rows) == ["-0.80", "-0.85"]
    assert all("conflict" in r.note for r in rows)


def test_rows_outside_the_spec_are_dropped_with_a_reason():
    rows = run_with([draft("fell by 1.1", "Fasting plasma glucose fell by 1.1 mmol/L with Zelnorin 10 mg at week 12.",
                           measure="fasting plasma glucose", unit="mmol/L"),
                     draft("-0.57", "| 10 mg daily | week 12 | −0.57 |", subject="Metformin")])
    assert len(rows) == 2 and all(r.dropped for r in rows)
    assert "measure" in rows[0].dropped and "subject" in rows[1].dropped


def test_bad_reply_is_retried_then_skipped():
    calls = []

    def ask(prompt):
        calls.append(prompt)
        return "not json"
    hit = FindHit(paper="P-t", passages=[PASSAGE])
    rows = extract.run(SPEC, [hit], "medical", RunConfig(), lm=RecordedLM("fake", ask), texts={"P-t": PAPER})
    assert rows == [] and len(calls) >= 2


def test_a_failed_model_service_fails_the_step_instead_of_skipping_the_passage():
    # a skipped passage would leave a short rows.jsonl that a rerun takes as done (silent data loss)
    calls = []

    def ask(prompt):
        calls.append(prompt)
        raise ConnectionRefusedError(111, "Connection refused")
    hit = FindHit(paper="P-t", passages=[PASSAGE])
    with pytest.raises(ConnectionRefusedError):
        extract.run(SPEC, [hit], "medical", RunConfig(), lm=RecordedLM("fake", ask), texts={"P-t": PAPER})
    assert len(calls) == 1   # not asked again as if the reply were bad


def test_spec_text_names_the_open_columns_and_the_prompt_gets_every_column():
    from evqa.extract.core import columns_json
    text = spec_text(SPEC)
    assert "amount, time, population" in text
    cols = json.loads(columns_json(SPEC.dimensions + [Dimension(key="t", question="?", why="w", fixed_value="24 weeks",
                                                               quote="24 weeks", type="ordered")]))
    assert cols[-1] == {"key": "t", "type": "ordered", "question": "?", "fixed": "24 weeks"}


def test_list_spec_without_subject_or_measure_keeps_any_row_as_written():
    from evqa.contracts import Row
    from evqa.extract.core import to_spec
    spec = SPEC.model_copy(update={"type": "list", "subjects": [], "comparator": None,
                                   "measure": Name(label="", known=False)})
    r = to_spec(Row(paper="P", subject="Zelnorin", measure="fasting plasma glucose", raw="-1.1", quote="q"), spec)
    assert r.dropped is None and (r.subject, r.measure) == ("Zelnorin", "fasting plasma glucose")
    text = spec_text(spec)
    assert "subjects: any subject" in text and "measure: any measure" in text


def test_a_subject_the_paper_never_names_is_dropped():
    """A paper on zelnorin read for a question on quarivo: the model wrote 'quarivo' on zelnorin's value."""
    spec = SPEC.model_copy(update={"subjects": [Name(label="quarivo")]})
    hit = FindHit(paper="P-t", screen="yes", passages=[PASSAGE])
    ask = lambda prompt: answer_for(prompt, [draft("-0.57", "| 10 mg daily | week 12 | −0.57 |", subject="quarivo")])  # noqa: E731
    rows = extract.run(spec, [hit], "medical", RunConfig(), lm=RecordedLM("fake", ask), texts={"P-t": PAPER})
    assert len(rows) == 1 and rows[0].dropped == "subject 'quarivo' is not named in the paper"


def test_a_code_name_find_found_counts_as_naming_the_subject():
    spec = SPEC.model_copy(update={"subjects": [Name(label="quarivo")]})
    hit = FindHit(paper="P-t", screen="yes", passages=[PASSAGE], details={"agent": ["Zelnorin"]})
    ask = lambda prompt: answer_for(prompt, [draft("-0.57", "| 10 mg daily | week 12 | −0.57 |", subject="quarivo")])  # noqa: E731
    rows = extract.run(spec, [hit], "medical", RunConfig(), lm=RecordedLM("fake", ask), texts={"P-t": PAPER})
    assert len(rows) == 1 and rows[0].dropped is None
