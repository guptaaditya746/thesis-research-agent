"""Spec step: the independent advisor. From the question text, the model's general knowledge and the user's answers
(benchmark: the intent card) it builds and locks the Spec. It never sees papers.

Steps (each LLM task is one Signature in prompts.py; code checks every output):
  1. core      ReadQuestionCore: subjects, comparator, measure; code keeps only parts written in the question (one
               repair call with the parts that are not)
  2. columns   ReadColumns (spec/columns.py): the question's typed columns (layers 1-2 of
               docs/design/evqa-protocol.md); a span read both as a subject and as a fixed column value is one of
               them: a setting when other subjects remain, else the subject
  3. type      ClassifyQuestion from the question text alone (the dataset's own type field is never read); code checks
               it fits (every type but list needs a measure; best and effect need a subject), one repair call per
               failed check; no accepted type: lookup (list when no measure), so the question still gets an answer
  4. by        best / trend / effect: PickBy names the column the answer is organised by (spec/columns.py); a
               question it cannot organise falls back to lookup (every value shown). An effect question with one
               subject and a comparator compares the two as subjects [A, B] (so Find and Extract fetch both).
  5. names     familiarity gate; known names get synonyms (generated, then checked by a second call) and a definition
  6. dialogue  at most 3 questions to the user; unasked points take the default ("all" for open columns)
  7. direction best and effect: higher_is_better
Unknown names (gate says unknown) get no synonyms and no definition: the advisor never makes up who a name is.
"""
from __future__ import annotations

import logging
import re
from collections.abc import Callable
from typing import Any

import dspy

from evqa.contracts import Dimension, Name, OpenPoint, RunConfig, Spec
from evqa.llm import service_failed
from evqa.lm import make_lm
from evqa.spec import columns as C
from evqa.spec import prompts as P

log = logging.getLogger(__name__)

ASK = {"measure_variant": "How should {measure} be measured?",
       "other_names": "I do not know {unknown}. Do you know other names for {it}?"}
MAX_QUESTIONS = 3
MAX_SYNONYMS = 8
ATTEMPTS = 3
ALL_RE = re.compile(r"\b(?:every|all)\b", re.IGNORECASE)

AskUser = Callable[[str, str], str | None]    # (point id, question text) -> the user's answer, None = no answer


class SpecError(ValueError):
    pass


# ---------------------------------------------------------------- llm helper
def _predict(sig: type[dspy.Signature], **inputs: Any) -> dspy.Prediction:
    """One Predict call under the current dspy.context. A reply that does not parse (or is empty: a reasoning loop
    that used up the tokens) is asked again, up to ATTEMPTS; each retry is a new recorded call that samples
    (evqa.lm), and the bad reply stays in the cache. The last failure is raised."""
    for attempt in range(ATTEMPTS):
        try:
            return dspy.Predict(sig)(**inputs, config={"attempt": attempt} if attempt else {})
        except Exception as e:   # noqa: BLE001 - DSPy raises several parse error types
            if attempt == ATTEMPTS - 1 or service_failed(e):
                raise
            log.warning("spec: %s attempt %d did not parse (%s); asking again", sig.__name__, attempt,
                        str(e).splitlines()[0])
    raise AssertionError("unreachable")


def _in_question(part: str, question: str) -> str | None:
    """The question's own spelling of `part`, or None when `part` is not a substring of the question."""
    part = (part or "").strip().strip('"').strip()
    if not part:
        return None
    i = question.lower().find(part.lower())
    return question[i:i + len(part)] if i >= 0 else None


# ---------------------------------------------------------------- 1. core
def not_in_question(core: dspy.Prediction, question: str) -> list[str]:
    """The non-empty parts of a ReadQuestionCore reply that are not written in the question."""
    parts = [str(v) for v in (core.subjects or [])] + [core.comparator or "", core.measure or ""]
    return [p for p in parts if p.strip() and _in_question(p, question) is None]


def read_core(question: str) -> dspy.Prediction:
    """ReadQuestionCore, plus one repair call when a part is not written in the question (code then drops what is
    still not written there)."""
    core = _predict(P.ReadQuestionCore, question=question, feedback="")
    missing = not_in_question(core, question)
    if missing:
        feedback = "Not written in the question: " + "; ".join(f'"{m}"' for m in missing) + \
                   ". Copy each part word for word from the question."
        log.warning("spec: ReadQuestionCore repair: %s", feedback)
        core = _predict(P.ReadQuestionCore, question=question, feedback=feedback)
    return core


# ---------------------------------------------------------------- 2. one span, one role
def _overlaps(a: str, b: str) -> bool:
    x, y = a.casefold().strip(), b.casefold().strip()
    return bool(x and y) and (x in y or y in x)


def settle(subjects: list[str], measure: str | None, dims: list[Dimension]) -> tuple[list[str], list[Dimension]]:
    """A span read both as a subject and as a fixed column value is a setting when other subjects remain, else the
    subject (the column is dropped). A fixed column whose value is the measure is dropped."""
    subjects = list(subjects)
    keep: list[Dimension] = []
    for d in dims:
        if d.fixed_value and measure and _overlaps(d.fixed_value, measure) and d.fixed_value.casefold() in \
                measure.casefold():
            log.warning("spec: dropped column %s=%r: it is the measure", d.key, d.fixed_value)
            continue
        for s in list(subjects):            # "sysA 50 ms" with an amount column "50 ms": the subject is "sysA"
            v = d.fixed_value
            if v and len(s) > len(v) and v.casefold() in s.casefold():
                i = s.casefold().find(v.casefold())
                rest = " ".join((s[:i] + " " + s[i + len(v):]).split())
                if rest:
                    subjects[subjects.index(s)] = rest
                    log.warning("spec: subject %r holds the setting %s=%r; subject %r", s, d.key, v, rest)
        hit = [s for s in subjects if d.fixed_value and _overlaps(s, d.fixed_value)]
        if hit and len(subjects) > len(hit):
            for s in hit:
                subjects.remove(s)
                log.warning("spec: %r is the setting %s, not a subject", s, d.key)
        elif hit:
            log.warning("spec: dropped column %s=%r: it is the subject", d.key, d.fixed_value)
            continue
        keep.append(d)
    return subjects, keep


# ---------------------------------------------------------------- 3. type
LEAD_IN = r"(?:at|after|before|in|on|for|among|between|across|over|within|under|with|by|during|from|of)\b[^,?]{0,60},\s*"
WH_PICK = re.compile(rf"^(?:{LEAD_IN})?(?:which|whose|who)\b", re.I)   # "At 12 weeks, which lowers ..."


def asks_which(question: str) -> bool:
    """True when the question's main clause opens with which / whose / who (after at most one short lead-in phrase
    that opens with a preposition and ends in a comma): it asks for a pick among options, not a yes/no about one difference."""
    return bool(WH_PICK.match(question.strip()))


def type_problem(qtype: str, subjects: list[str], measure: str | None, question: str = "") -> str:
    """'' when the type fits the question's parts, else the failed check in plain words."""
    if qtype not in P.QUESTION_TYPES:
        return f"type {qtype!r} is not one of {', '.join(P.QUESTION_TYPES)}"
    if qtype != "list" and not measure:
        return f"a {qtype} question needs a measure, and the question names none; only a list question has none"
    if qtype in ("best", "effect") and not subjects:
        return f"a {qtype} question compares named subjects or settings of a subject, and the question names none"
    if qtype == "effect" and len(subjects) >= 2 and asks_which(question):
        return ("the question asks which of the named options wins (it opens with which / whose / who), so it wants "
                "a winner, not a yes/no about one difference")
    return ""


def question_type(question: str, subjects: list[str], measure: str | None) -> str:
    """ClassifyQuestion with code checks; a rejected reply gets a repair call with the failed check (ATTEMPTS)."""
    feedback, why = "", ""
    for _ in range(ATTEMPTS):
        out = _predict(P.ClassifyQuestion, question=question, feedback=feedback)
        qtype = str(out.type or "").strip().strip('"').lower()
        why = type_problem(qtype, subjects, measure, question)
        if not why:
            return qtype
        log.warning("spec: type %r rejected: %s", qtype, why)
        feedback = f'Rejected reply: type "{qtype}". Failed check: {why}. Reply with another type.'
    fallback = "lookup" if measure else "list"     # shows every fitting value; never fails the question
    log.warning("spec: no accepted type for %r (%s); answered as %s", question, why, fallback)
    return fallback


# ---------------------------------------------------------------- 5. names
def _clean(names: list[Any], label: str) -> list[str]:
    seen, out = {label.lower()}, []
    for n in names or []:
        n = str(n).strip()
        if n and len(n) <= 60 and n.lower() not in seen:
            seen.add(n.lower())
            out.append(n)
    return out[:MAX_SYNONYMS]


def name(label: str, role: str, question: str, check_lm: dspy.BaseLM) -> Name:
    """Familiarity gate, then (known names only) synonyms checked by a second call, and the one-line definition.
    An empty label (a list question that names no measure) is no name: no call, known False."""
    if not label:
        return Name(label="", known=False)
    gate = _predict(P.KnowName, name=label, role=role, question=question)
    definition = (gate.definition or "").strip()
    known = gate.known is True and bool(definition)   # a "known" name the model cannot define counts as unknown
    if not known:
        return Name(label=label, known=False)
    cands = _clean(_predict(P.OtherNames, name=label, definition=definition).synonyms, label)
    synonyms = cands
    if cands:
        with dspy.context(lm=check_lm):
            same = _predict(P.CheckNames, name=label, definition=definition, candidates=cands).same
        if isinstance(same, list) and len(same) == len(cands) and all(isinstance(x, bool) for x in same):
            synonyms = [c for c, ok in zip(cands, same, strict=True) if ok]
        else:
            log.warning("spec: synonym check for %r gave %r for %d candidates; keeping none", label, same, len(cands))
            synonyms = []
    return Name(label=label, synonyms=synonyms, definition=definition, known=True)


def user_names(label: str, answer: str) -> list[str]:
    """Names the user's answer gives for `label`, kept only when copied from the answer."""
    if not answer.strip():
        return []
    got = _predict(P.ReadUserNames, name=label, answer=answer).names or []
    return _clean([n for n in got if _in_question(str(n), answer)], label)


# ---------------------------------------------------------------- 6. dialogue
def _answers_from_card(question: dict[str, Any]) -> AskUser:
    card = {c["point"]: c.get("answer", "") for c in question.get("intent_card", [])}
    return lambda point, _ask: card.get(point)


def dialogue(open_dims: list[Dimension], meta: dict[str, str], ask_user: AskUser | None, source: str
             ) -> tuple[list[OpenPoint], list[dict[str, str]], dict[str, str]]:
    """Ask at most MAX_QUESTIONS points: the meta points (other names, how the measure is measured) first, then the
    open columns. Returns the open points, the turns, and the fixed values the user's answers gave to open columns
    (an answer that is not "all"/"every")."""
    prompts = {**meta, **{d.key: d.question for d in open_dims}}
    ordered = [p for p in ("other_names", "measure_variant") if p in meta] + [d.key for d in open_dims]
    answers, turns = {}, []
    for point in ordered:
        if ask_user is None or len(turns) >= MAX_QUESTIONS:
            break
        answer = ask_user(point, prompts[point])
        if answer is not None:
            answers[point] = answer
            turns.append({"point": point, "ask": prompts[point], "answer": answer})
    points, chosen = [], {}
    for point in [d.key for d in open_dims] + list(meta):
        answer = answers.get(point)
        if point in meta:
            choice = answer if answer is not None else ("none" if point == "other_names" else "as the papers report it")
        else:
            choice = "all" if answer is None or ALL_RE.search(answer) else answer.strip()
            if choice != "all":
                chosen[point] = choice
        points.append(OpenPoint(id=point, question=prompts[point], choice=choice,
                                source=source if answer is not None else "default"))
    return points, turns, chosen


# ---------------------------------------------------------------- the step
def run(question: dict[str, Any], cfg: RunConfig, ask_user: AskUser | None = None) -> Spec:
    """Build and seal the Spec of one question record (qid, question, intent_card; its `type` is not read).

    Benchmark mode: the user's answers come from the intent card by point id (code lookup). Presentation mode: from
    `ask_user(point_id, ask_text)` (the UI hook); without one, every open point takes its default."""
    text = question["question"]
    lm = make_lm(cfg.llm_for("spec"))
    check_lm = make_lm(cfg.llm_for("spec_check"))
    with dspy.context(lm=lm, adapter=dspy.JSONAdapter()):
        core = read_core(text)
        subjects_raw = [v for item in (core.subjects or []) if (v := _in_question(str(item), text))]
        subjects_raw = list({s.casefold(): s for s in reversed(subjects_raw)}.values())[::-1]
        measure_raw = _in_question(core.measure, text)
        comparator_raw = _in_question(core.comparator, text)
        dims = C.select(text, subjects_raw, measure_raw or "", lm)
        subjects_raw, dims = settle(subjects_raw, measure_raw, dims)
        if comparator_raw:
            dims = [d for d in dims if not (d.fixed_value and _overlaps(d.fixed_value, comparator_raw))]
        if not subjects_raw and measure_raw is None and not any(d.fixed_value for d in dims):
            raise SpecError(f"could not read a subject, a measure or a setting from {text!r}")
        qtype = question_type(text, subjects_raw, measure_raw)
        by = ""
        if qtype in ("best", "trend", "effect"):
            by, dims, problem = C.pick_by(text, qtype, subjects_raw, bool(comparator_raw), dims, lm)
            if problem:
                log.warning("spec: %s question cannot be organised (%s); answered as lookup", qtype, problem)
                qtype, by = "lookup", ""
        if qtype == "effect" and not by and len(subjects_raw) == 1 and comparator_raw:
            subjects_raw, comparator_raw = [*subjects_raw, comparator_raw], None   # B gets its own rows too
        if qtype == "effect" and len(subjects_raw) > 2 and not by:
            log.warning("spec: effect question with %d subjects; the first two are compared", len(subjects_raw))
            subjects_raw = subjects_raw[:2]
        subjects = [name(s, "subject", text, check_lm) for s in subjects_raw]
        comparator = name(comparator_raw, "comparator", text, check_lm) if comparator_raw else None
        measure = name(measure_raw or "", "measure", text, check_lm)

        unknown = [n for n in (*subjects, comparator, measure) if n is not None and n.label and not n.known]
        meta: dict[str, str] = {}
        if measure.label:
            meta["measure_variant"] = ASK["measure_variant"].format(measure=measure.label)
        if unknown:
            meta["other_names"] = ASK["other_names"].format(
                unknown=" or ".join(n.label for n in unknown), it="it" if len(unknown) == 1 else "them")
        if cfg.mode == "benchmark":
            ask_user, source = _answers_from_card(question), "card"
        else:
            source = "user"
        open_dims = [d for d in dims if not d.fixed_value and d.key != by and d.kind == "setting"]
        points, turns, chosen = dialogue(open_dims, meta, ask_user, source)
        dims = [d.model_copy(update={"fixed_value": chosen[d.key], "quote": chosen[d.key]}) if d.key in chosen else d
                for d in dims]

        other = next((t["answer"] for t in turns if t["point"] == "other_names"), "")
        for n in unknown:
            n.synonyms = user_names(n.label, other)

        higher = None
        if qtype in ("best", "effect"):
            d = _predict(P.Direction, question=text, measure=measure.label)
            if not isinstance(d.higher_is_better, bool):
                raise SpecError(f"higher_is_better is not a bool: {d.higher_is_better!r}")
            higher = d.higher_is_better

    columns = [d.key for d in dims if not d.fixed_value and d.kind == "setting"]
    return Spec(qid=question["qid"], question=text, type=qtype, subjects=subjects, comparator=comparator,
                measure=measure, open_points=points, columns=columns, higher_is_better=higher, by=by,
                dialogue=turns, dimensions=dims, locked=True).seal()
