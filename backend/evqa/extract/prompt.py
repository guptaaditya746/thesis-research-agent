"""The LLM tasks of Extract.

ExtractRows: read one passage and write one row per reported value of the asked measure, with one cell per column.

Contract (docs/prompt-writing.md):
  in   paper_context  the paper's title and abstract
       setup          the paper's passages Find marked as context (setup text, settings, test results), capped
       passage        the marked passage (a table or text) to read
       question_spec  what is asked, as plain lines made by code from the Spec (subjects, comparator, measure)
       columns        JSON list of the question's columns {key, type, question, fixed}
  out  rows           list of RowDraft; [] when the passage reports no value of the measure for the subjects
  accepted by code    quote anchored in paper.md and holding the value (quote_ok); subject and measure in the spec
                      (else the row is kept with a `dropped` reason); value read by norm.py, never by the model; each
                      cell's quote anchored in paper.md and holding the cell's value (else the cell is "not stated");
                      a value given as a difference is worked out by code from the other subject's row.

ReadResultCells: the result columns (kind "result", e.g. whether a difference is significant) of one paper's rows,
read from all its marked passages (such statements are often in a sentence about a comparison, not in the row).

VerifyCells: a separate, blind check of the cells (generation and verification are separate calls).

Versions: extract-rows-v3 (8 Dec 2026, typed columns, docs/design/evqa-protocol.md): fixed slot fields (group, amount,
time) replaced by one cell per question column; new `setup` input; values given only as a difference
(relative_to, difference_sign); examples from medicine and retrieval. v2 (21 Nov 2026) and v1 are in git:
extract/prompt.py at git commit 71852d9. verify-cells-v1 (8 Dec 2026) is the cell form of VerifySettings v2 (extract/settings_v2.py
at git commit 71852d9).
8 Dec 2026, overfitting fix 1 (docs/design/evqa-protocol.md): extract-rows-v5, verify-cells-v3 and
read-result-cells-v2 have the same rules and outputs, but every example (and the field words in the rules and field
descriptions) comes from crop, school and materials studies; the earlier examples used Webis-style names (OrbitRank,
CoralQA, re-ranking depth, fine-tuning) and medical-guard words (placebo, HbA1c, "aged 65 or over"). The previous texts
were not committed: a copy is in runs/evqa/prompts-before-overfit-fix1/ (git-ignored).
"""
from __future__ import annotations

import dspy
from pydantic import BaseModel, Field

PROMPT_VERSION = "extract-rows-v5"   # v5 (8 Dec): examples from fields no test set uses (overfitting fix 1)
#   v4 (8 Dec): cell values in the paper's words, with an example
#   (v3 let the model copy the question's wording, which the quote check then rejected: round 2, p01/p02)
VERIFY_VERSION = "verify-cells-v3"   # v3 (8 Dec): examples from fields no test set uses (overfitting fix 1)
#   v2 (8 Dec): candidates carry the result's own number (a table row holds
#   several); table-header example. v1 had no number and rejected column headers of two-column tables (round 1, p05).
RESULTS_VERSION = "read-result-cells-v2"   # v2 (8 Dec): examples from fields no test set uses (overfitting fix 1);
#   v1 (8 Dec 2026): first version


class CellDraft(BaseModel):
    column: str = Field(description="a column key from `columns`")
    value: str = Field("not stated", description="the column's value for this result, copied from the paper")
    quote: str = Field("", description="the words of the paper that state the value (table header, row, caption or "
                                       "sentence), copied; '' when not stated")


class RowDraft(BaseModel):
    subject: str = Field(description="the thing the value is for; the question's name when it is the same thing")
    comparator: str | None = Field(None, description="what the value is measured against, e.g. untreated plots; "
                                                       "null if none")
    measure: str = Field(description="the measured quantity; the question's measure words when it is that measure")
    cells: list[CellDraft] = Field(default_factory=list, description="one per column in `columns`")
    statistic: str = Field("value", description="e.g. 'mean', 'mean difference vs control', 'place'")
    raw: str = Field(description="the number exactly as written in the quote, e.g. '0.412', '-0.78', 'reduced by 0.5'")
    unit: str = Field("", description="unit as the paper writes it (sentence or table header), e.g. 'kg'; '' if none")
    quote: str = Field(description="the full sentence or the full table row (from | to |) holding the value, copied")
    relative_to: str = Field("", description="when the passage gives this subject's number only as a difference to "
                                             "another subject's value: that other subject; else ''")
    difference_sign: str = Field("", description="with relative_to: '+' when this subject's value is above the other "
                                                 "subject's, '-' when below; else ''")


class ExtractRows(dspy.Signature):
    """Write one row for every value in the passage that reports the question's measure for a question subject.

    One row per number. For each row fill subject, comparator, measure and statistic, and one cell per column in
    `columns`: the column's value for that result and a quote copied from the paper that states it. Take a cell
    from the passage first (the table row, the column header, the caption), then from `setup` and `paper_context`
    when they state it for this result. Write a cell's value in the paper's own words, copied from its quote, even
    when the question words it differently (question "heavy clay", paper "clay content above 40%" -> value "clay
    content above 40%"); code compares it with the question. A cell the paper does not state for this result is value "not
    stated" with quote "". Name subject and measure with the question's words when they are the same thing. Keep the paper's
    own wording in raw and quote: raw is the number as printed (with a direction word such as "reduced by" when the
    sentence uses one) and quote is the whole sentence or table row copied character for character. A table cell
    "-" or empty is no value: no row. When the passage gives a subject's number only as a difference to another
    subject ("B scores 0.05 below A"), write the row for that subject with raw the difference, relative_to the other
    subject and difference_sign "+" or "-". Skip values of other measures and other subjects. Return rows = [] when
    the passage has no value of the measure for a question subject.

    Example (crops, sentence): passage "In season 2, Corvan given 90 kg/ha of nitrogen out-yielded the
    unfertilised plots by 1.3 t/ha." subjects Corvan, measure grain yield, columns [season (ordered), nitrogen_rate
    (number)] -> [{subject "Corvan", comparator "unfertilised plots", measure "grain yield", cells [{column "season",
    value "season 2", quote "In season 2"}, {column "nitrogen_rate", value "90 kg/ha", quote "given 90 kg/ha of
    nitrogen"}], statistic "mean difference vs control", raw "out-yielded the unfertilised plots by 1.3", unit
    "t/ha", quote "In season 2, Corvan given 90 kg/ha of nitrogen out-yielded the unfertilised plots by 1.3
    t/ha."}]
    Example (materials, table; the setting is in the header and the row label; a dash is no value): passage
    "| Alloy | 20 C (2 mm sheet) | 300 C (2 mm sheet) |\\n| AX-3 (cold rolled) | 412 | – |", subjects AX-3, measure
    tensile strength (caption "Tensile strength in MPa per test temperature"), columns [test_temperature (ordered),
    sheet_thickness (number), processing (name)] -> one row: subject "AX-3", measure "tensile strength", cells
    [{column "test_temperature", value "20 C", quote "| Alloy | 20 C (2 mm sheet) | 300 C (2 mm sheet) |"}, {column
    "sheet_thickness", value "2 mm", quote "20 C (2 mm sheet)"}, {column "processing", value "cold rolled", quote
    "AX-3 (cold rolled)"}], raw "412", unit "MPa", quote "| AX-3 (cold rolled) | 412 | – |"; no row for 300 C.
    Example (a difference only): passage "In the spring tests, Pathway Reading pupils scored 4 points above the
    phonics-drill pupils." subjects Pathway Reading, phonics drills, measure reading score -> a row for phonics
    drills with raw "4", relative_to "Pathway Reading", difference_sign "-", quote the sentence (Pathway Reading's own
    value comes from its own row elsewhere).
    Example (nothing to extract): passage "Soil moisture was logged with buried probes in every plot." -> rows
    []."""
    paper_context: str = dspy.InputField(desc="title and abstract of the paper")
    setup: str = dspy.InputField(desc="setup and context passages of the paper (may state settings for its results)")
    passage: str = dspy.InputField(desc="the passage to read (text or a Markdown table)")
    question_spec: str = dspy.InputField(desc="what the question asks: subjects, comparator, measure")
    columns: str = dspy.InputField(desc="JSON list of the question's columns {key, type, question, fixed}")
    rows: list[RowDraft] = dspy.OutputField(desc="one row per value; [] when there is none")


class ResultCell(BaseModel):
    row: str
    column: str
    value: str = "not stated"
    quote: str = ""


class ReadResultCells(dspy.Signature):
    """For each listed result of one paper, read what the paper says about the asked result columns.

    Input: columns (JSON list of {key, question}: what the question asks about each result besides its number);
    results (JSON list of {id, subject, cells, quote}: the paper's results); source (the paper's excerpts).
    Output cells: one {row, column, value, quote} for each result and column the source states: row is a result id,
    column a key from columns, quote the sentence or words of the source that state it (copied exactly) and value
    the stated outcome copied from inside the quote. A statement about a comparison between two results (a test
    between A and B) applies to both results. Leave out what the source does not state for that result.

    Example (school): columns [{"key":"test_result"}], results [{"id":"1","subject":"Pathway Reading","cells":
    {"grade":"grade 3"},"quote":"| Pathway Reading | grade 3 | 6.1 |"}], source "In grade 3 the gain over the
    comparison classes held up in a Mann-Whitney test (p = 0.02)." -> [{"row":"1","column":"test_result","value":
    "held up in a Mann-Whitney test (p = 0.02)","quote":"In grade 3 the gain over the comparison classes held up in a
    Mann-Whitney test (p = 0.02)."}]
    Example (crops): columns [{"key":"test_result"}], results [{"id":"1","subject":"Corvan","cells":
    {"irrigation":"rain-fed"}}, {"id":"2","subject":"Corvan","cells":{"irrigation":"drip irrigated"}}], source
    "Analysis of variance showed no reliable yield gap between rain-fed and drip irrigated Corvan plots." -> two
    cells, rows "1" and "2", value "no reliable yield gap", quote "Analysis of variance showed no reliable yield gap
    between rain-fed and drip irrigated Corvan plots."
    Example (not stated): a source that reports no test for these results -> []."""
    columns: str = dspy.InputField()
    results: str = dspy.InputField()
    source: str = dspy.InputField()
    cells: list[ResultCell] = dspy.OutputField(desc="one per stated result cell; [] when none")


class CellVerdict(BaseModel):
    id: str
    supported: bool


class VerifyCells(dspy.Signature):
    """Check, for each candidate, whether the source states that the column has this value for this result.

    Input: source is the paper's excerpts; candidates is a JSON list of {id, result, number, column, value, quote}:
    result is the sentence or table row the result is in, number the result's own number inside it (a table row
    can hold several numbers, one per table column), quote the paper's words given as support for the value.
    Output: verdicts, one {id, supported} per candidate, ids copied exactly. supported is true when the source
    states the value for this number: a table header states it for the numbers in its column, a caption or a setup
    sentence for every result it covers, the row label for the numbers in its row. supported is false when the quote
    describes another result (another column, row, table or part of the study), background or earlier work, or does
    not establish the value. Do not add or infer values.

    Example (a table: the header names the column of the number): source "| Variety | Clay | Sand |\n| Ellery |
    5.2 | 3.9 |", candidates [{id "1", result "| Ellery | 5.2 | 3.9 |", number "3.9", column "soil", value "Sand",
    quote "| Variety | Clay | Sand |"}, {id "2", result "| Ellery | 5.2 | 3.9 |", number "3.9", column "soil", value
    "Clay", quote "| Variety | Clay | Sand |"}] -> [{id "1", supported true}, {id "2", supported false}].
    Example (setup for the whole study): source "Every plot received 60 kg/ha of nitrogen. | Ellery | 5.2 |",
    candidate {id "3", result "| Ellery | 5.2 |", number "5.2", column "nitrogen_rate", value "60 kg/ha", quote
    "Every plot received 60 kg/ha of nitrogen."} -> [{id "3", supported true}].
    Example (earlier work): source "Prior studies used 700 C. Our specimens were tested at 500 C. Strength was 410
    MPa.", candidate {id "4", result "Strength was 410 MPa.", number "410", column "temperature", value "700 C",
    quote "Prior studies used 700 C"} -> [{id "4", supported false}].
    Example: candidates [] -> []."""
    source: str = dspy.InputField()
    candidates: str = dspy.InputField()
    verdicts: list[CellVerdict] = dspy.OutputField()


def field_first(sig: type[dspy.Signature], name: str) -> type[dspy.Signature]:
    """The same signature (instructions and fields) with field `name` moved to the front."""
    order = [name, *(n for n in sig.fields if n != name)]
    return dspy.Signature({n: (sig.fields[n].annotation, sig.fields[n]) for n in order}, sig.instructions)
