"""The question's columns (docs/design/evqa-protocol.md, layers 1 and 2): ReadColumns proposes them, code checks each
one; PickBy names the column a best/trend/effect answer is organised by, code checks it fits the type.

Code checks (a failed check goes back once as feedback, then the column is dropped):
  key        snake_case, not repeated
  question   a short ask and a one-line why are given
  type/kind  name|number|ordered and setting|result
  value      fixed value and quote both empty, or both copied from the question with the value inside the quote; a
             number/ordered value holds a number
The column's key is the model's own words; code never chooses keys from a list.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

import dspy

from evqa.contracts import Dimension
from evqa.llm import service_failed
from evqa.spec.prompts import DraftColumn, PickBy, ReadColumns

log = logging.getLogger(__name__)
KEY = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")
TYPES = ("name", "number", "ordered")
KINDS = ("setting", "result")
ATTEMPTS = 2


def _found(part: str, question: str) -> bool:
    return bool(part) and part.casefold() in question.casefold()


def checked(drafts: list[DraftColumn], question: str) -> tuple[list[Dimension], list[str]]:
    kept, errors, seen = [], [], set()
    for d in drafts:
        key = (d.key or "").strip()
        if not KEY.fullmatch(key) or key in seen:
            errors.append(f"invalid or repeated key {d.key!r}")
            continue
        if not (d.question or "").strip() or not (d.why or "").strip():
            errors.append(f"{key}: question or why missing")
            continue
        if d.type not in TYPES:
            errors.append(f"{key}: type {d.type!r} is not one of {', '.join(TYPES)}")
            continue
        if d.kind not in KINDS:
            errors.append(f"{key}: kind {d.kind!r} is not one of {', '.join(KINDS)}")
            continue
        value, quote = (d.value or "").strip(), (d.quote or "").strip()
        if bool(value) != bool(quote) or (quote and (not _found(quote, question)
                                                     or value.casefold() not in quote.casefold())):
            errors.append(f"{key}: value and quote must both be copied from the question (value inside quote)")
            continue
        if value and d.type in ("number", "ordered") and not re.search(r"\d", value):
            errors.append(f"{key}: a {d.type} value needs a number; use type name or leave the value empty")
            continue
        if value and d.kind == "result":
            errors.append(f"{key}: a result column has no fixed value")
            continue
        i = question.casefold().find(value.casefold()) if value else -1
        seen.add(key)
        kept.append(Dimension(key=key, question=d.question.strip(), why=d.why.strip(),
                              fixed_value=question[i:i + len(value)] if i >= 0 else value,
                              quote=quote, type=d.type, kind=d.kind))
    return kept, errors


def select(question: str, subjects: list[str], measure: str, lm: dspy.BaseLM) -> list[Dimension]:
    """ReadColumns with code checks; one repair call with the failed checks; the checked columns of the last
    readable reply are kept."""
    feedback, accepted = "", []
    for attempt in range(ATTEMPTS):
        try:
            with dspy.context(lm=lm, adapter=dspy.JSONAdapter()):
                out = dspy.Predict(ReadColumns)(question=question, subjects=json.dumps(subjects), measure=measure,
                                                feedback=feedback, config={"attempt": attempt} if attempt else {})
            drafts = [d if isinstance(d, DraftColumn) else DraftColumn.model_validate(d) for d in out.columns or []]
            accepted, failures = checked(drafts, question)
            if not failures:
                return accepted
            feedback = "Failed checks: " + "; ".join(failures)
            log.warning("spec: ReadColumns repair: %s", feedback)
        except Exception as exc:   # noqa: BLE001 - an unreadable reply is one failed attempt
            if service_failed(exc):
                raise
            feedback = f"Output unreadable: {type(exc).__name__}"
    return accepted


_SUFFIXES = ("ing", "ed", "es", "s")


def _stem(w: str) -> str:
    for suf in _SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: -len(suf)]
    return w


def named_in(key: str, question: str) -> bool:
    """True when a word of a column key ("candidate_depth") appears, by its stem, as a word of the question."""
    words = [_stem(w) for w in re.findall(r"[a-z]+", question.lower())]
    return any(_stem(k) in words for k in key.split("_") if len(k) >= 3)


def by_problem(qtype: str, by: str, subjects: list[str], has_comparator: bool, dims: list[Dimension],
               question: str = "", new: str = "") -> str:
    """'' when `by` fits the type, else the failed check in plain words. `new` is the key of a column PickBy made up
    in this reply (not one ReadColumns read from the question)."""
    keys = {d.key: d for d in dims if d.kind == "setting"}
    if by and by not in keys:
        return f"by {by!r} is not one of the setting columns {sorted(keys)}"
    if qtype == "trend":
        if not by:
            return "a trend answer needs a column to order by; give one of the columns or a new ordered column"
        if keys[by].type == "name":
            return f"column {by!r} is a name column; a trend is ordered by an amount (type ordered)"
        if by == new and question and not named_in(by, question):
            return (f"column {by!r} is not named in the question; a trend follows an amount the question names "
                    "(\"as Z grows\", \"over time\")")
    if qtype == "best" and not by and len(subjects) < 2:
        return "the question lists fewer than two subjects, so the candidates must be the values of a column"
    if qtype == "effect" and not by and len(subjects) < 2 and not has_comparator:
        return ("the question names one subject and no comparator, so the two compared options must be two values "
                "of a column")
    return ""


def pick_by(question: str, qtype: str, subjects: list[str], has_comparator: bool, dims: list[Dimension],
            lm: dspy.BaseLM) -> tuple[str, list[Dimension], str]:
    """(by, columns, problem): PickBy with checks and one repair call. A new column the model names is added (open).
    The by column of a trend or best answer is always open (its fixed value, if any, is dropped). problem is "" when
    accepted, else the last failed check (the caller decides what to do)."""
    feedback, why = "", "no reply"
    dims = list(dims)
    for attempt in range(ATTEMPTS):
        try:
            with dspy.context(lm=lm, adapter=dspy.JSONAdapter()):
                out = dspy.Predict(PickBy)(question=question, type=qtype, subjects=subjects,
                                           columns=json.dumps([{"key": d.key, "type": d.type, "value": d.fixed_value}
                                                               for d in dims if d.kind == "setting"]),
                                           feedback=feedback, config={"attempt": attempt} if attempt else {})
        except Exception as exc:   # noqa: BLE001
            if service_failed(exc):
                raise
            feedback, why = f"Output unreadable: {type(exc).__name__}", "unreadable reply"
            continue
        by = str(out.by or "").strip()
        new_key, new_type = str(out.new_key or "").strip(), str(out.new_type or "").strip()
        candidate_dims = list(dims)
        if not by and new_key:
            if not KEY.fullmatch(new_key) or any(d.key == new_key for d in dims) or new_type not in TYPES:
                why = f"new column {new_key!r} ({new_type!r}) needs a new snake_case key and a type from {TYPES}"
                feedback = f'Rejected reply: by "{by}", new_key "{new_key}". Failed check: {why}.'
                continue
            candidate_dims.append(Dimension(key=new_key, question=str(out.new_question or f"Which {new_key}?").strip(),
                                   why=f"the {qtype} answer is organised by it", type=new_type))
            by = new_key
        why = by_problem(qtype, by, subjects, has_comparator, candidate_dims, question,
                         new_key if by == new_key else "")
        if not why:
            if by and qtype in ("trend", "best", "effect"):
                candidate_dims = [d.model_copy(update={"fixed_value": "", "quote": ""}) if d.key == by else d for d in candidate_dims]
            return by, candidate_dims, ""
        feedback = f'Rejected reply: by "{by}". Failed check: {why}. Reply again.'
        log.warning("spec: PickBy rejected: %s", why)
    return "", dims, why


def as_json(dims: list[Dimension]) -> list[dict[str, Any]]:
    return [d.model_dump() for d in dims]
