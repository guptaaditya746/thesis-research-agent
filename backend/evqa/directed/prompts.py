"""The model tasks of the directed prototype (docs/prompt-writing.md: one task, typed output, examples, code checks).

MakeChecklist   question -> what the answer must establish (subject, measure, conditions, operation).
NextAction      the agent's one next step, chosen from the checklist and the evidence record.
ProposeFindings the fixed-order variant's reader: opened source text -> findings (same shape the agent submits).
VerifyFinding   a separate, blind check: does the shown source state each part of one finding?

Examples come from crop, school and materials studies (fields no test set uses; tests/test_prompt_examples.py).
Versions: directed-v1 (8 Dec 2026, first version).
"""
from __future__ import annotations

from typing import Literal

import dspy
from pydantic import BaseModel, Field

PROMPTS_VERSION = "directed-v1"


class Condition(BaseModel):
    id: str = Field(description="c1, c2, ... in order")
    text: str = Field(description="the condition's words, copied exactly from the question")


class Checklist(BaseModel):
    subject: str = Field(description="what the value is for, copied from the question; '' when it names none")
    measure: str = Field(description="the measured quantity, copied from the question")
    conditions: list[Condition] = Field(default_factory=list,
                                        description="every condition a value must meet to count")
    operation: Literal["lookup", "best"] = Field(description="lookup: report the value(s); best: choose among values")
    candidates: list[str] = Field(default_factory=list,
                                  description="best: the options the question names, copied; [] when it names none")
    direction: Literal["higher", "lower", ""] = Field("", description="best: which value wins; '' for lookup")


class MakeChecklist(dspy.Signature):
    """List what an answer to a question about research results must establish.

    Input: question; feedback ("" or the failed checks of your last reply).
    Output checklist:
    - subject and measure: the words of the question.
    - conditions: each condition a value must meet to count (a place, a group, a stage, an amount), with its words
      copied exactly from the question. Words that only say where to look ("in the studies") are not conditions.
    - operation: "best" when the question asks which option or which value is best, largest or smallest; else
      "lookup". candidates: the options a best question names. direction: "higher" or "lower" for best.
    Accepted by code: every copied text is in the question.

    Examples:
    1) normal: "What grain yield did Corvan wheat give on clay soil in the dry season?" -> subject "Corvan wheat",
       measure "grain yield", conditions [{"id":"c1","text":"on clay soil"},{"id":"c2","text":"in the dry season"}],
       operation "lookup"
    2) confusing (a choice inside the question is an operation, not a condition): "Which of Duraseal and Zinclar
       lost the least mass in salt spray?" -> subject "", measure "lost the least mass", conditions
       [{"id":"c1","text":"in salt spray"}], operation "best", candidates ["Duraseal","Zinclar"], direction "lower"
    3) missing (no condition): "How hard is alloy AX-3?" -> subject "alloy AX-3", measure "hard", conditions [],
       operation "lookup"
    """

    question: str = dspy.InputField()
    feedback: str = dspy.InputField(desc='"" on the first call; on a repair the rejected reply and failed checks')
    checklist: Checklist = dspy.OutputField()


class ConditionValue(BaseModel):
    id: str = Field(description="the checklist condition id this establishes")
    value: str = Field(description="the condition as the source states it, in the source's own words")
    ref: str = Field(description="reference of the passage holding the quote, e.g. P3:12")
    quote: str = Field(description="words copied exactly from that passage, containing the value")


class FindingDraft(BaseModel):
    subject: str = Field(description="what the value is for, in the source's words")
    measure: str = Field(description="the measure, in the source's words")
    value: str = Field(description="the number exactly as printed")
    value_ref: str = Field(description="reference of the passage that prints the number")
    value_quote: str = Field(description="words copied exactly from that passage, containing the number")
    conditions: list[ConditionValue] = Field(default_factory=list,
                                             description="only the conditions the source establishes for this value")


class NextAction(dspy.Signature):
    """Choose the one next step that best closes an open requirement of the checklist.

    Input: question; checklist; record (the evidence so far: open requirements, verified, disputed and rejected
    findings with the reasons, references already opened, searches done); last_result (what the last step
    returned); calls_left (model calls left; each submit also costs one verification call).
    Actions:
    - search: terms = 1 to 4 exact words or short phrases that the missing fact's text would contain (a name, a
      label, a heading word). Returns passage references and snippets.
    - open_context: ref = a reference from a search result or an opened text. Returns the passage with its heading,
      table caption and the passages around it.
    - submit_finding: finding = one value with its quotes, copied from opened text. A condition goes in only when
      the opened text states it for this value (a row label, a table caption or header, a heading above it).
    - stop: when every requirement is verified, or when what is still open cannot be found.
    After a rejection, read its reason: copy the source's own words, reread the context, or search elsewhere.
    reason: one short line naming the requirement and the evidence that led to this step.

    Examples:
    1) normal: record shows nothing yet for "grain yield of Corvan wheat" -> action "search", terms ["Corvan",
       "grain yield"]
    2) confusing: a finding was rejected with reason "value is not copied from the quote" because it gave
       "dry season" while the row says "(season dry)" -> action "submit_finding" with the condition value "season dry"
    3) missing: the value is verified, condition c2 "in the dry season" is open, two searches for "dry" found no
       passage that ties the value to a season -> action "stop", reason "c2 is not stated for this value"
    """

    question: str = dspy.InputField()
    checklist: str = dspy.InputField(desc="JSON")
    record: str = dspy.InputField(desc="JSON")
    last_result: str = dspy.InputField()
    calls_left: int = dspy.InputField()
    action: Literal["search", "open_context", "submit_finding", "stop"] = dspy.OutputField()
    terms: list[str] = dspy.OutputField(desc="search only, else []")
    ref: str = dspy.OutputField(desc='open_context only, else ""')
    finding: FindingDraft | None = dspy.OutputField(desc="submit_finding only, else null")
    reason: str = dspy.OutputField()


class ProposeFindings(dspy.Signature):
    """Read the opened source text and write one finding per value of the checklist's measure for its subject.

    Input: question; checklist; source (passages, each starting with its reference in brackets); feedback ("" or
    the rejected findings with the reason each was rejected).
    Output findings: each value with the number as printed, its reference and an exact quote. Add a condition only
    when the source states it for this value (row label, table caption or header, a heading above it), in the
    source's own words. [] when the source reports no such value.
    Accepted by code: every quote is in the passage its reference names, and holds the value.

    Examples:
    1) normal: source "[P2:7] Table 3. Grain yield (t/ha), dry season | Corvan | 4.1 |", checklist subject "Corvan
       wheat", conditions c1 "in the dry season" -> one finding value "4.1", condition c1 value "dry season", quote
       "Table 3. Grain yield (t/ha), dry season"
    2) confusing (feedback says "value is not copied from the quote": the reply used the question's words) ->
       write the condition in the source's words, e.g. "season dry" instead of "dry season" when the row says so
    3) missing: the source gives the yield but no season -> the finding without c1
    """

    question: str = dspy.InputField()
    checklist: str = dspy.InputField(desc="JSON")
    source: str = dspy.InputField()
    feedback: str = dspy.InputField()
    findings: list[FindingDraft] = dspy.OutputField()


class PartVerdict(BaseModel):
    part: str = Field(description='"value" or a condition id')
    supported: bool
    reason: str = Field(description="one short line; for false, what the source says instead or that it is silent")


class VerifyFinding(dspy.Signature):
    """Check one finding against the source text alone. You did not write it.

    Input: source (passages, each starting with its reference); finding (JSON: subject, measure, value, quote, and
    conditions each with the requirement it should meet, the value and the quote).
    Output verdicts, one per part: "value" = the source states this number as this measure for this subject; each
    condition id = the source ties this condition to this same number (its row, the table caption or header, or a
    heading above it), and it means the requirement. false when the source is silent or says otherwise.

    Examples:
    1) normal: source "Table 3. Grain yield, dry season | Corvan | 4.1 |", value 4.1 for Corvan, c1 requirement "in
       the dry season" value "dry season" -> value true, c1 true
    2) confusing: the caption says "wet season" and a later paragraph mentions a dry season -> c1 false, "the table
       is for the wet season"
    3) missing: the table has no season anywhere near it -> c1 false, "no season is stated for this table"
    """

    source: str = dspy.InputField()
    finding: str = dspy.InputField(desc="JSON")
    verdicts: list[PartVerdict] = dspy.OutputField()
