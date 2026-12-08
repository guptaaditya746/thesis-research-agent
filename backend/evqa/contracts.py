"""The files every step writes and the UI and eval read. One pydantic model per file; nothing else is a contract.

Run folder (runs/evqa/<run_id>/):
  config.yaml            the run config (RunConfig), hashed into run_id
  events.jsonl           Event, one per step start/end/LLM call summary/problem
  <qid>/spec.json        Spec           (Spec step; never sees papers or seed)
  <qid>/find.jsonl       FindHit        (one per paper kept, with the marked passages)
  <qid>/columns.json     Columns        (the question's columns plus the open columns read from the found papers)
  <qid>/rows.jsonl       Row            (Extract: one per value, quote-checked)
  <qid>/settings.jsonl   audit of Extract's cell checks and cell verifier (per paper)
  <qid>/links.jsonl      Link           (Link: setting sets judged same/different/unknown, generator + verifier)
  <qid>/answer.json      Answer         (Answer: code only)
  <qid>/answer_text.json TextAnswer     (baseline runs only: the system's own answer text, evqa/baselines)
  <qid>/claims.json      thesis_scorer.schema.TextClaims (`evqa eval --text`: the values the answer text states)
  baseline/              the baseline system's own files (questions it was given, raw answers, run_info.json)
Pipeline steps read ONLY: data/dataset/<domain>/questions/*.jsonl (question + intent card) and
data/dataset/<domain>/*/paper.md. Never data/seed (seed wall test).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import (BaseModel, ConfigDict, Field, SerializerFunctionWrapHandler, field_validator, model_serializer,
                      model_validator)

Backend = Literal["qwen", "claude", "openrouter"]
System = Literal["evqa", "paperqa2-rag", "paperqa2-agent", "long-context"]   # who answers (baselines: evqa/baselines)
BASELINE_SYSTEMS = ("paperqa2-rag", "paperqa2-agent", "long-context")
QuestionType = Literal["lookup", "best", "effect", "trend", "list"]   # what the user asks (Spec decides it from the
                                                                       # question text; dataset labels such as
                                                                       # absent/near_miss are not question types)


class _DropEmpty(BaseModel):
    """Optional fields added after a contract was first written are left out of the JSON while they are empty, so
    files of the older kinds stay byte-identical (and Spec.sha256 stays the same)."""
    _drop_when_empty: tuple[str, ...] = ()

    @model_serializer(mode="wrap")
    def _drop(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        out = handler(self)
        for k in self._drop_when_empty:
            if k in out and out[k] in (None, [], {}):
                del out[k]
        return out


# ---------------------------------------------------------------- run config
# The config models refuse unknown keys (extra="forbid"): a typo in a config file (`search_term: false`) stops the
# load instead of being dropped while the run quietly uses the default. Refusing keys does not change run_id.
_STRICT = ConfigDict(extra="forbid")
STEP_NAMES = ("spec", "spec_check", "find", "columns", "extract", "link")   # every name the code passes to llm_for


class StepLLM(BaseModel):
    model_config = _STRICT
    backend: Backend = "qwen"
    model: str = "orch-model"          # qwen: LiteLLM alias; claude: full model id (claude-haiku-5-5)
    think: bool = False                # qwen: False (default, Aditya 21 Nov) sends enable_thinking=false (no reasoning trace, no reasoning
                                       # loop that eats max_tokens); for small, well-specified tasks


class FindConfig(BaseModel):
    model_config = _STRICT
    search_terms: bool = True          # the model lists other wordings to search exactly (off for the ablation)
    screen_max_papers: int = 20        # papers the LLM screen reads
    agent_max_steps: int = 6           # gap-filling agent cap (code-enforced)
    agent: bool = True                 # switch off for the ablation


class ExtractConfig(BaseModel):
    model_config = _STRICT
    extras: bool = True                # extra settings the paper varies but Spec did not list (off for the ablation)


class LinkConfig(BaseModel):
    model_config = _STRICT
    verifier: bool = True              # False: the generator's verdict is accepted unverified (ablation)
    max_pairs: int = 40                # code cap on setting-set pairs judged per question


class BaselineConfig(BaseModel):
    """Settings handed to the baseline system unchanged (the thesis-baselines repo checks them: each system's
    DEFAULTS). The model and think flag come from RunConfig.llm, so every system runs on the same model."""
    model_config = _STRICT
    settings: dict[str, Any] = Field(default_factory=dict)


class RunConfig(BaseModel):
    model_config = _STRICT
    name: str = "slice1"
    domain: str = "webis"
    mode: Literal["benchmark", "presentation"] = "benchmark"
    split: Literal["practice", "test"] = "test"
    questions: list[str] = Field(default_factory=list)   # empty = every question of the split
    llm: StepLLM = StepLLM()
    steps: dict[str, StepLLM] = Field(default_factory=dict)   # per-step override; keys from STEP_NAMES
    find: FindConfig = FindConfig()
    closed_book: bool = False          # no papers: Find returns nothing (the ~0 sanity run)
    extract: ExtractConfig | None = None   # None = defaults; left out of run_id while None (old run ids stay)
    links: LinkConfig | None = None
    system: System | None = None       # None = evqa (left out of run_id while None, so old run ids stay)
    baseline: BaselineConfig | None = None

    @model_validator(mode="after")
    def _baseline_fits(self) -> RunConfig:
        """A baseline answers with its own method: evqa's step settings would be silently unused, so they are
        refused; a baseline calls its model through LiteLLM: the Qwen gateway, or Claude through evqa.claude_gateway
        (llm.backend: claude, with LITELLM_BASE_URL pointing at it; 24 Nov 2026)."""
        if self.is_baseline():
            if self.steps or self.extract or self.links or self.closed_book:
                raise ValueError("a baseline system takes no evqa steps/extract/links/closed_book settings")
            if self.llm.backend not in ("qwen", "claude"):
                raise ValueError("baseline systems run on the qwen gateway or the claude gateway (llm.backend: "
                                 "qwen or claude)")
        elif self.baseline is not None:
            raise ValueError("baseline settings need a baseline system (system: paperqa2-rag, ...)")
        return self

    def is_baseline(self) -> bool:
        return self.system in BASELINE_SYSTEMS

    @field_validator("steps")
    @classmethod
    def _known_steps(cls, v: dict[str, StepLLM]) -> dict[str, StepLLM]:
        """A step override under a name no step asks for would never be used, so it is refused."""
        unknown = sorted(set(v) - set(STEP_NAMES))
        if unknown:
            raise ValueError(f"unknown step(s) {unknown}; known steps: {list(STEP_NAMES)}")
        return v

    def llm_for(self, step: str) -> StepLLM:
        return self.steps.get(step, self.llm)

    def run_id(self) -> str:
        blob = json.dumps(self.model_dump(mode="json", exclude_none=True), sort_keys=True)
        return f"{self.name}-{hashlib.sha256(blob.encode()).hexdigest()[:10]}"

    @classmethod
    def load(cls, path: Path) -> RunConfig:
        return cls.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})


# ---------------------------------------------------------------- domain-free settings (the question's columns)
ColumnType = Literal["name", "number", "ordered"]   # name: a category; number: a single amount; ordered: an amount
                                                    # the values can be sorted by (docs/design/evqa-protocol.md)


class Dimension(_DropEmpty):
    """One column of the question's table. The key is the model's own words (snake_case), never a key from a list in
    code. fixed_value set: the question fixes it (quote copied from the question); empty: an open column, every value
    is shown. kind "result": a property of the reported result the question asks about (e.g. a test outcome); it is
    shown, never used to match or group rows."""
    key: str
    question: str
    why: str
    fixed_value: str = ""
    quote: str = ""
    type: ColumnType = "name"
    kind: Literal["setting", "result"] = "setting"
    source: Literal["question", "paper"] = "question"   # paper: read from a found paper's headers/captions/setup
    paper: str = ""                                     # source paper: the paper the quote is from

    _drop_when_empty = ("paper",)


class Columns(BaseModel):
    """columns.json: every column of one question: the Spec's (from the question) and the open ones found in the
    papers (source paper), with the papers' reading audit."""
    qid: str
    columns: list[Dimension] = Field(default_factory=list)
    audit: list[dict[str, Any]] = Field(default_factory=list)


class Setting(BaseModel):
    dimension: str
    value: str = "not stated"
    quote: str = ""
    source: Literal["row", "paper"] = "paper"
    note: str = ""
    extra: bool = False
    start: int | None = None           # offsets of the quote in paper.md (anchor.spans), for provenance
    end: int | None = None


class SettingSet(BaseModel):
    id: str
    paper: str
    settings: list[Setting] = Field(default_factory=list)
    label: str = ""


class Link(BaseModel):
    """Are two setting sets the same on the given dimensions? `a`/`b` are SettingSet ids, or QUESTION for the
    question's own fixed values. Generator and blind verifier are separate LLM calls; code accepts a verdict only
    when both agree and the quotes check, else the link is "unknown" (kept apart, shown as can't tell)."""
    a: str
    b: str
    dimensions: list[str] = Field(default_factory=list)   # the dimension keys judged
    verdict: Literal["same", "different", "unknown"] = "unknown"   # accepted verdict (code)
    differs_on: list[str] = Field(default_factory=list)
    quote_a: str = ""
    quote_b: str = ""
    generator: str = ""                # the generator's verdict ("" = no call)
    verifier: str = ""                 # the verifier's verdict ("" = no call, or verifier off)
    by: Literal["llm", "code", "cap"] = "llm"   # code: identical stated values / same paper; cap: not judged
    note: str = ""


QUESTION = "question"


# ---------------------------------------------------------------- spec
class Name(BaseModel):
    label: str                         # the name as the user (or question) gives it
    synonyms: list[str] = []           # other names the advisor knows from general knowledge
    definition: str = ""               # one line, plain words
    known: bool = True                 # familiarity gate: False = the advisor does not know this name


class OpenPoint(BaseModel):
    id: str                            # a column key, measure_variant or other_names
    question: str                      # what the advisor asked (or would ask)
    choice: str                        # "all" or a fixed value
    source: Literal["user", "card", "default"] = "card"


class Spec(_DropEmpty):
    qid: str
    question: str
    type: QuestionType                 # from the question text only (spec/build.py ClassifyQuestion)
    subjects: list[Name]               # the thing(s) asked about; best: the candidates (when `by` is ""); effect:
                                       # [A, B] when two things are compared (A first); list: may be []
    comparator: Name | None = None     # lookup/best: a reference the reported values are measured against
    measure: Name                      # list: label "" when the question names no measure
    open_points: list[OpenPoint] = []
    columns: list[str] = []            # open setting columns the answer table shows (keys of `dimensions`)
    dimensions: list[Dimension] = Field(default_factory=list)   # the question's columns (fixed and open)
    higher_is_better: bool | None = None
    by: str = ""                       # best: "" = the subjects are the candidates, else the column whose values are;
                                       # trend: the ordered column the values are sorted by; effect: "" = two
                                       # subjects, else the column whose two values are compared for one subject
    dialogue: list[dict[str, str]] = []   # advisor questions and the answers it got (<= 3)
    locked: bool = True
    sha256: str = ""                   # of the spec without this field

    _drop_when_empty = ("by", "dimensions")

    def fixed_dims(self) -> list[Dimension]:
        return [d for d in self.dimensions if d.fixed_value and d.kind == "setting"]

    def dim(self, key: str) -> Dimension | None:
        return next((d for d in self.dimensions if d.key == key), None)

    def seal(self) -> Spec:
        body = self.model_dump(mode="json")
        body.pop("sha256", None)
        self.sha256 = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        return self


# ---------------------------------------------------------------- find
class Passage(BaseModel):
    start: int                         # character offsets in paper.md
    end: int
    text: str
    kind: Literal["table", "text"] = "text"
    columns: list[str] = []            # spec columns this passage can fill (LLM marking)
    # optional, Find details for the UI (added by Find, 21 Nov)
    role: Literal["value", "context"] = "value"   # value: states values of the measure; context: states a column's
                                                  # value (e.g. the population) for the paper's values
    subjects: list[str] = []           # spec subject labels whose values the passage holds (LLM marking)
    section: str = ""                  # nearest Markdown heading above the passage
    quote: str = ""                    # the marker's short quote; code checked it is inside `text`


class FindHit(BaseModel):
    paper: str                         # paper id (folder name)
    sources: list[Literal["regex", "terms", "agent", "bm25"]] = []   # bm25: only in runs made before 21 Nov
    screen: Literal["yes", "no", "unsure"] = "unsure"
    screen_reason: str = ""
    passages: list[Passage] = []
    details: dict[str, Any] = {}       # optional, per sub-step findings: regex terms, search terms, agent terms, marks


# ---------------------------------------------------------------- extract
class StdValue(BaseModel):
    value: str                         # decimal as text, signed for a change
    unit: str                          # QUDT / ex IRI
    decimals: int
    sign_basis: Literal["change", "level"] = "change"
    low: str | None = None
    high: str | None = None


class Row(BaseModel):
    paper: str
    subject: str
    comparator: str | None = None
    measure: str
    settings: str | None = None        # id of the row's cells (setting_set); rows of one paper with the same cells share it
    setting_set: SettingSet | None = None   # the row's cells: one Setting per column, each with its own quote
    relative_to: str | None = None     # the number is given only as a difference to this subject's value ("0.14 below
                                       # X"); code works the value out from X's row with the same cells (std, note)
    statistic: str = "value"
    std: StdValue | None = None        # None when norm.py could not read it ("can't compare")
    raw: str                           # the paper's own wording of the value
    quote: str                         # verbatim sentence or table row
    quote_start: int = -1              # offsets of the quote in paper.md (-1 = not found)
    quote_end: int = -1
    quote_ok: bool = False             # code: the quote is in the paper and holds the same value
    unit_text: str = ""                # the unit as the paper writes it (sentence or table header), read by norm.py
    also: list[str] = []               # Extract merge: other quotes of the same paper stating the same value
    note: str = ""                     # code notes: ambiguous anchor picked, conflict with another value, ...
    dropped: str | None = None         # Extract: why the row is outside the spec (other subject/measure); Answer skips it


# ---------------------------------------------------------------- answer
class AnswerRow(BaseModel):
    cells: dict[str, str]              # column -> value, e.g. {"cutoff": "@10", "group": "..."}
    value: str                         # standard form, e.g. "-0.78"
    unit: str
    rows: list[int] = []               # indexes into rows.jsonl


class BestGroup(BaseModel):
    group: dict[str, str] = {}         # the open-point values this group fixes ({} = one group)
    winner: str | None = None
    margin: str | None = None
    status: Literal["winner", "tie", "not_reported"] = "winner"
    note: str = ""
    ranking: list[dict[str, Any]] = []  # best first: {candidate, value, unit, cells (own open points), rows}
    missing: list[str] = []            # candidates with no row in this group


class EffectEntry(BaseModel):
    """effect: one difference A - B (in `unit`), for one study/group."""
    basis: Literal["head_to_head", "same_comparator", "vs_comparator", "same_settings", "by_column"]
                                       # head_to_head: one row of A vs B (or B vs A, sign flipped);
                                       # same_comparator: A vs C and B vs C in the same group, each its best value;
                                       # vs_comparator: the row of A against the comparator, as reported;
                                       # same_settings: a row of A and a row of B with the same cells;
                                       # by_column: two rows of A that differ only in the column Spec.by
    group: dict[str, str] = {}         # the settings this difference holds for (open cells, comparator C, paper)
    a: str
    b: str
    a_value: str | None = None         # same_comparator / same_settings / by_column: the two values
    b_value: str | None = None
    result: dict[str, str] = {}        # result columns (e.g. a test outcome) the two rows state, column -> value
    difference: str                    # A - B
    unit: str
    step: str                          # rounding step of the printed values; |difference| <= step: no clear difference
    verdict: str                       # "<A> better" | "<B> better" | "no clear difference" (direction from the spec)
    papers: list[str] = []
    rows: list[int] = []


class TrendSeries(BaseModel):
    """trend: one ordered series of values for one group (the other open columns)."""
    group: dict[str, str] = {}
    axis: str                          # the column the points are ordered by (Spec.by)
    points: list[dict[str, Any]] = []  # in order: {at, value, unit, papers, rows}
    direction: Literal["decreasing", "increasing", "flat", "mixed", "one point", "unclear"]
    note: str = ""                     # unclear: papers give different values at one point (see Answer.conflicts)


class PaperEntry(BaseModel):
    """list: one paper that tested the subject, with the rows and quotes that show it."""
    paper: str
    rows: list[int] = []
    quotes: list[str] = []
    design: dict[str, list[str]] = {}  # what the rows say about the study: subject, measure and each open column
                                       # (distinct values)


class Conflict(BaseModel):
    """Two or more papers give values for the same fact (subject, comparator, every open setting column) that
    differ by more than the rounding step. Any type; every value stays in the answer."""
    cells: dict[str, str]
    spread: str                        # max - min, in `unit`
    step: str
    unit: str
    values: list[dict[str, Any]] = []  # {paper, value, unit, rows}


class CantTell(BaseModel):
    """A row that may answer the question, but whose settings could not be linked to it ("can't tell")."""
    row: int
    paper: str
    value: str = ""
    reason: str = ""


class Answer(_DropEmpty):
    qid: str
    type: QuestionType
    columns: list[str] = []
    table: list[AnswerRow] = []
    groups: list[BestGroup] = []       # best only
    sentence: str = ""                 # one plain sentence made by code
    not_reported: bool = False
    # optional, per type (added 21 Nov; left out of the JSON when empty)
    effects: list[EffectEntry] = []    # effect
    trend: list[TrendSeries] = []      # trend
    papers: list[PaperEntry] = []      # list
    items: list[str] = []              # list: the subjects with a fitting row (when the question names no subject)
    conflicts: list[Conflict] = []     # any type
    cant_tell: list[CantTell] = []     # rows whose fit could not be decided by accepted links (shown, not used)

    _drop_when_empty = ("effects", "trend", "papers", "items", "conflicts", "cant_tell")


# ---------------------------------------------------------------- baseline answers and text claims
class TextAnswer(BaseModel):
    """answer_text.json of a baseline run: what the system answered, as text (thesis-baselines contract.py)."""
    qid: str
    system: str
    text: str = ""
    cannot_answer: bool = False        # the system said it cannot answer
    citations: list[str] = []          # paper ids the answer cites
    tokens: dict[str, int] = {}        # {"prompt", "completion"}
    seconds: float = 0.0
    error: str | None = None


# ---------------------------------------------------------------- events
class Event(BaseModel):
    ts: float
    qid: str | None = None
    step: str                          # spec | find | extract | answer | eval | run
    kind: Literal["start", "end", "llm", "problem", "info"]
    data: dict[str, Any] = {}


# ---------------------------------------------------------------- io helpers
def write_json(path: Path, model: BaseModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, models: list[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(m.model_dump_json() + "\n" for m in models), encoding="utf-8")


def read_jsonl(path: Path, cls: type[BaseModel]) -> list[Any]:
    if not path.is_file():
        return []
    return [cls.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
