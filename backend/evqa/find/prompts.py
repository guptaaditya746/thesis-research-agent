"""The three model tasks of Find, one DSPy Signature each (docs/prompt-writing.md: one task, typed output, examples,
code-checked acceptance). Code renders the spec as plain text (`pipeline.spec_text`); the model never sees eval data.

- ScreenPaper: is this paper about the spec? yes / no / unsure + one-line reason.
- MarkPassages: which numbered passages hold values for the spec (or a column's value), with a checkable quote.
- NextSearch: the gap-filling agent's one step: propose one search term for an open gap, or stop.
- SearchTerms: other wordings papers may use for the spec's subjects and measure (exact-word search, no index).

Version: find-prompts v5 (8 Dec 2026; history at PROMPTS_VERSION below)."""
from __future__ import annotations

from typing import Literal

import dspy
from pydantic import BaseModel

# v3 (21 Nov 2026): ScreenPaper and MarkPassages take the paper first and the spec last (vLLM prefix caching).
# v4 (8 Dec 2026, typed columns, docs/design/evqa-protocol.md): every prompt reworded without fixed slots, with
# examples from two fields (medicine and information retrieval); the spec text names fixed and open columns by key.
# The v3 texts are in git: find/prompts.py at git commit 71852d9.
# v5 (8 Dec 2026, overfitting fix 1, docs/design/evqa-protocol.md): the examples used the Webis practice set's kind of
# names (OrbitRank, CoralQA, nDCG@10, re-ranking depth) and the medical guard's (drugA, HbA1c, metformin). Every
# example is rewritten from crop, school and materials studies (fields no test set uses; tests/test_prompt_examples.py);
# rules and outputs unchanged. The v4 text was not committed: a copy is in runs/evqa/prompts-before-overfit-fix1/.
PROMPTS_VERSION = "find-prompts-v5"


class ScreenPaper(dspy.Signature):
    """Decide whether one paper can give values for a question's spec.

    Inputs: `spec` (what the user wants: subjects, measure, the settings the question fixes, open columns), and the
    paper's `title`, `abstract` and some `passages` that a search matched.

    decision:
    - "yes": the paper reports the measure for at least one spec subject (or a name the spec says the papers use for
      it; any subject when the spec names none), and it does not contradict a setting the question fixes.
    - "no": the paper is about other subjects only, never reports the measure, or reports only values that a fixed
      setting excludes (the spec fixes "after 90 days" and the paper reports days 30 and 180 only; the spec fixes
      soil "clay" and the paper reports sandy and loam plots only).
    - "unsure": the text shown does not settle it.
    An open column never excludes a paper: a paper on the same subject in another group, at another amount or in
    another place is "yes" when that column is open.
    reason: one short line naming the fact that decided it.

    Example: spec subject "Pathway Reading", measure "reading score", open column grade; paper "Pathway Reading in
    grade 6 classrooms" reports reading scores -> yes, "reports reading score for Pathway Reading; grade is open".
    Example: spec subject "Corvan", measure "grain yield", fixed soil = clay; paper reports Corvan's grain yield on
    sandy soil only -> no, "Corvan only on sandy soil, spec fixes clay".
    Example: spec subject "alloy AX-3"; paper about "alloy BT-9" only -> no, "about BT-9, not AX-3".
    Example: spec subject "Duraseal"; abstract names Duraseal but not which properties were measured -> unsure."""
    title: str = dspy.InputField()
    abstract: str = dspy.InputField()
    passages: str = dspy.InputField(desc="passages of the paper that the search matched")
    spec: str = dspy.InputField(desc="the question's spec in plain text")
    decision: Literal["yes", "no", "unsure"] = dspy.OutputField()
    reason: str = dspy.OutputField(desc="one short line")


class Mark(BaseModel):
    id: int                                  # the passage number shown in brackets
    role: Literal["value", "context"]
    quote: str                               # a short piece copied exactly from that passage
    subjects: list[str] = []                 # spec subject labels the values are for
    columns: list[str] = []                  # spec column keys the passage states


class MarkPassages(dspy.Signature):
    """Mark the passages of one paper that a reader needs to fill the spec's answer table.

    Inputs: `spec` (subjects, measure, fixed settings, open columns) and `passages`, each shown as
    "[number] (section) text".

    Output `marks`, one per useful passage:
    - id: the passage number.
    - role: "value" when the passage states at least one number of the spec's measure for a spec subject (a table
      row or a sentence); "context" when it states no such value but states a setting the paper's values depend on
      (the setup sentence that says which group took part, which place or soil was used, how the specimens were
      prepared, which amounts were given), or a test result about the values.
    - quote: a short piece (a few words up to one sentence) copied exactly from that passage.
    - subjects: the spec subject labels (as written in the spec) whose values the passage holds; [] for context.
    - columns: the spec column keys (fixed or open, as written in the spec) whose value the passage itself states.
    A paragraph that gives values without naming the measure counts when its section or the sentence before makes
    clear which measure it is. Leave out passages that only describe other measures, other subjects, or plans.
    Return [] when no passage helps.

    Example (crops): [7] (3.2 Grain yield) "In the second season, Corvan yielded 0.6 t/ha more than the local check
    variety." with subject Corvan, measure grain yield, open column season -> {"id": 7, "role": "value", "quote":
    "In the second season, Corvan yielded 0.6 t/ha more than the local check variety", "subjects": ["Corvan"],
    "columns": ["season"]}.
    Example (materials): [12] (Methods) "All specimens were annealed at 450 C for 30 minutes before testing." with
    column annealing_temperature -> {"id": 12, "role": "context", "quote": "annealed at 450 C for 30 minutes",
    "subjects": [], "columns": ["annealing_temperature"]}.
    Example: a table of another measure (plant height when the measure is grain yield) -> not marked."""
    passages: str = dspy.InputField(desc="numbered passages of one paper")
    spec: str = dspy.InputField(desc="the question's spec in plain text")
    marks: list[Mark] = dspy.OutputField(desc="one entry per useful passage; [] when none")


class NextSearch(dspy.Signature):
    """Propose one search term that may close a gap in what the search has found, or stop.

    Inputs: `spec`; `gap` (what is still missing, in plain words); `tried` (terms already searched); `text` (pieces
    of the papers, each starting with its paper id).

    kind:
    - "other_name": the text defines another name for a spec subject right next to it, such as a code name in
      brackets ("Corvan (CV-21)", "Duraseal (DS-4)") or "also called ...". term = that other name, copied exactly.
    - "search": a word or short phrase, copied from the text, that papers holding the missing values are likely
      to use. term = that phrase.
    - "stop": nothing in the text suggests a new term. term = "".
    Never repeat a term from `tried`. reason: one short line saying where in the text the term comes from.

    Example: text "P-1: Plots were sown with Corvan (CV-21) in March." gap "other names of Corvan" -> kind
    "other_name", term "CV-21", reason "P-1 gives CV-21 in brackets after Corvan".
    Example: text without any other name for Pathway Reading, gap "other names of Pathway Reading" -> kind "stop",
    term "".
    Example: gap "no passage states the soil of the values", text "P-2: ... yields on the Brookmoor clay plots
    ..." -> kind "search", term "Brookmoor clay"."""
    spec: str = dspy.InputField(desc="the question's spec in plain text")
    gap: str = dspy.InputField(desc="what is still missing")
    tried: list[str] = dspy.InputField(desc="terms already searched")
    text: str = dspy.InputField(desc="pieces of the papers, each starting with its paper id")
    kind: Literal["other_name", "search", "stop"] = dspy.OutputField()
    term: str = dspy.OutputField(desc="copied exactly from the text; empty for stop")
    reason: str = dspy.OutputField(desc="one short line")


class Term(BaseModel):
    target: str                              # a spec subject label, or "measure"
    term: str                                # a word or short phrase a paper may write


class SearchTerms(dspy.Signature):
    """List other wordings that research papers may use for the spec's subjects and measure, so that an exact-word
    search can find the papers. You see no papers; use only general knowledge.

    Input: `spec` (subjects with their known other names, the measure, fixed settings).

    Output `terms`, at most 12 entries, each {target, term}:
    - target: a subject label exactly as written in the spec, or "measure".
    - term: a word or short phrase (at most 6 words) a paper may write for that target: an abbreviation, a full
      form, a spelling variant (British/American), a brand or code name you know, or a common plain-word name. Not
      the target itself, not a name the spec already lists, not a class of things, not a general word ("level",
      "change", "score").
    A subject you do not know (the spec says "no other names known") gets no terms. Return [] when you know no
    other wording.

    Example: subject "polyvinyl chloride", measure "ultimate tensile strength" -> [{"target": "measure", "term":
    "UTS"}, {"target": "measure", "term": "tensile strength at break"}, {"target": "polyvinyl chloride", "term":
    "PVC"}].
    Example: measure "Vickers hardness" -> [{"target": "measure", "term": "HV"}, {"target": "measure", "term":
    "Vickers hardness number"}]; not "Brinell hardness" (another scale).
    Example: subject "Corvan" (no other names known), measure "plant height" -> []."""
    spec: str = dspy.InputField(desc="the question's spec in plain text")
    terms: list[Term] = dspy.OutputField(desc="at most 12 {target, term}; [] when none")


# ---------------------------------------------------------------- predecessors (find-prompts-v2 field order)
def _first(sig: type[dspy.Signature], name: str) -> type[dspy.Signature]:
    """The same signature (instructions and fields) with field `name` moved to the front."""
    order = [name, *(n for n in sig.fields if n != name)]
    return dspy.Signature({n: (sig.fields[n].annotation, sig.fields[n]) for n in order}, sig.instructions)


ScreenPaperV2 = _first(ScreenPaper, "spec")
MarkPassagesV2 = _first(MarkPassages, "spec")
