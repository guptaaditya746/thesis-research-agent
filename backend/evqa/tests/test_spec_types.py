"""Spec for the question types, with a fake LM: the type comes from the question (never the record's `type`), a
rejected type is repaired with the failed check, effect puts a comparator among the subjects, trend and best organise
by a column (PickBy) that stays open, list may have no measure or no subject, unknown names get nothing made up."""
from __future__ import annotations

import json
import re

import pytest

from evqa import lm
from evqa.contracts import RunConfig
from evqa.spec import build
from evqa.spec import run as spec_run

CARD = [{"point": p, "label": p, "ask": "?", "answer": a} for p, a in (
    ("amount", "Show every dose."), ("time", "Only 24 weeks."),
    ("population", "Show every patient group, kept apart."),
    ("measure_variant", "The mean difference vs placebo."),
    ("other_names", "I know no other names. Use the names in the question."))]
KNOWN = {"pain score": "A patient-rated score of pain.", "FEV1": "Air breathed out in one second.",
         "ibuprofen": "A painkiller.", "naproxen": "A painkiller."}


def col(key, type_="name", value="", quote=""):
    return {"key": key, "question": f"Which {key}?", "why": "It can vary.", "type": type_, "kind": "setting",
            "value": value, "quote": quote}


# question -> (fake type replies in order, core reply, columns, PickBy replies in order)
CASES = {
    "Does zorvatinel lower pain score more than naproxen does?": (
        ["effect"], {"subjects": ["zorvatinel"], "comparator": "naproxen", "measure": "pain score"}, [], [""]),
    "Is ibuprofen 400 mg better than placebo for pain score?": (
        ["effect"], {"subjects": ["ibuprofen"], "comparator": "placebo", "measure": "pain score"},
        [col("amount", "number", "400 mg", "ibuprofen 400 mg")], [""]),
    "How does the effect of naproxen on pain score at 12 weeks change with the dose?": (
        ["trend"], {"subjects": ["naproxen"], "measure": "pain score"},
        [col("amount", "number"), col("time", "ordered", "12 weeks", "at 12 weeks")], ["amount"]),
    "How does the effect of naproxen 500 mg on pain score change over time from 4 weeks?": (
        ["trend"], {"subjects": ["naproxen"], "measure": "pain score"},
        [col("amount", "number", "500 mg", "naproxen 500 mg"), col("time", "ordered", "4 weeks", "from 4 weeks")],
        ["time"]),
    "Which trials tested trelvanex?": (
        ["list"], {"subjects": ["trelvanex"], "measure": ""}, [], []),
    "Which studies report FEV1 in older adults?": (
        ["list"], {"subjects": [], "measure": "FEV1"}, [col("population", "name", "older adults", "in older adults")],
        []),
    "What does naproxen do to pain score?": (            # first reply is not a type
        ["summary", "lookup"], {"subjects": ["naproxen"], "measure": "pain score"}, [], []),
    "Which dose of naproxen works best on pain score?": (   # best, but PickBy names no column twice
        ["best"], {"subjects": ["naproxen"], "measure": "pain score"}, [col("amount", "number")], ["", ""]),
    "How much does qelvorin change pain score?": (
        ["bogus", "bogus", "bogus"], {"subjects": ["qelvorin"], "measure": "pain score"}, [], []),
}
calls: list[str] = []


def field(prompt: str, name: str) -> str:
    user = prompt.rsplit("[user]\n", 1)[-1].rsplit("\n\nRespond with", 1)[0]
    m = re.findall(rf"\[\[ ## {name} ## \]\]\n(.*?)(?=\n\n\[\[ ## |\Z)", user, re.DOTALL)
    return m[-1].strip() if m else ""


def _nth(prompt: str, marker: str) -> int:
    return sum(marker in c and field(c, "question") == field(prompt, "question") for c in calls)


def fake(prompt: str) -> str:
    calls.append(prompt)
    if "List the columns of the table" in prompt:
        return json.dumps({"columns": CASES[field(prompt, "question")][2]})
    if "Read the subjects, the comparator and the measure" in prompt:
        parse = CASES[field(prompt, "question")][1]
        return json.dumps({"subjects": parse["subjects"], "comparator": parse.get("comparator", ""),
                           "measure": parse["measure"]})
    if "Say what kind of answer" in prompt:
        replies = CASES[field(prompt, "question")][0]
        n = _nth(prompt, "Say what kind of answer")
        return json.dumps({"type": replies[min(n, len(replies)) - 1], "reason": "fake"})
    if "Say which column a best, trend or effect answer" in prompt:
        replies = CASES[field(prompt, "question")][3]
        n = _nth(prompt, "Say which column")
        return json.dumps({"by": replies[min(n, len(replies)) - 1], "new_key": "", "new_type": "",
                           "new_question": "", "reason": "fake"})
    if "Say whether you know this name" in prompt:
        name = field(prompt, "name")
        return json.dumps({"known": name in KNOWN, "definition": KNOWN.get(name, "")})
    if "List other names that mean exactly" in prompt:
        return json.dumps({"synonyms": []})
    if "The user was asked for other names" in prompt:
        return json.dumps({"names": []})
    if "compares options" in prompt:
        return json.dumps({"higher_is_better": False, "reason": "lower pain is better"})
    raise AssertionError(f"unexpected prompt: {prompt[:300]}")


@pytest.fixture(autouse=True)
def fake_lm(tmp_path, monkeypatch):
    monkeypatch.setattr(lm, "CACHE_FILE", tmp_path / "cache.jsonl")
    monkeypatch.setattr(lm, "_caches", {})
    monkeypatch.setattr(build, "make_lm", lambda cfg: lm.make_lm(cfg, ask=fake))
    calls.clear()


def run(question: str, record_type: str = "lookup"):
    return spec_run({"qid": "Q", "type": record_type, "question": question, "intent_card": CARD}, RunConfig())


def fixed(s):
    return {d.key: d.fixed_value for d in s.fixed_dims()}


def test_effect_with_a_comparator_compares_two_subjects():
    s = run("Does zorvatinel lower pain score more than naproxen does?", record_type="near_miss")
    assert s.type == "effect" and [n.label for n in s.subjects] == ["zorvatinel", "naproxen"]
    assert s.comparator is None and s.higher_is_better is False and s.by == ""
    assert s.subjects[0].known is False and s.subjects[0].synonyms == []      # unknown: nothing made up


def test_effect_against_a_control_also_fetches_the_control_as_a_subject():
    """No word list decides what a control is: the comparator becomes subject B (its own rows are fetched; a row of
    A that names it as comparator is still read head to head)."""
    s = run("Is ibuprofen 400 mg better than placebo for pain score?")
    assert [n.label for n in s.subjects] == ["ibuprofen", "placebo"] and s.comparator is None
    assert fixed(s) == {"amount": "400 mg"}


def test_trend_over_an_amount_is_an_open_column():
    s = run("How does the effect of naproxen on pain score at 12 weeks change with the dose?")
    assert s.type == "trend" and s.by == "amount" and "amount" in s.columns
    assert fixed(s) == {"time": "12 weeks"} and s.higher_is_better is None


def test_trend_over_time_unfixes_the_time_and_is_not_asked():
    s = run("How does the effect of naproxen 500 mg on pain score change over time from 4 weeks?")
    assert s.by == "time" and "time" not in fixed(s) and "time" in s.columns
    assert "time" not in {p.id for p in s.open_points}      # the card's "Only 24 weeks." is never applied


def test_list_without_a_measure_or_without_a_subject():
    s = run("Which trials tested trelvanex?")
    assert s.type == "list" and s.measure.label == "" and [n.label for n in s.subjects] == ["trelvanex"]
    assert not any("Say whether you know this name" in c and field(c, "name") == "" for c in calls)
    s = run("Which studies report FEV1 in older adults?")
    assert s.subjects == [] and s.measure.label == "FEV1" and fixed(s) == {"population": "older adults"}


def test_a_rejected_type_gets_a_repair_call_with_the_failed_check():
    s = run("What does naproxen do to pain score?", record_type="best")
    assert s.type == "lookup"
    repair = [c for c in calls if "Say what kind of answer" in c][-1]
    assert "Failed check" in field(repair, "feedback") and "summary" in field(repair, "feedback")


def test_a_best_question_without_candidates_falls_back_to_lookup():
    s = run("Which dose of naproxen works best on pain score?")
    assert s.type == "lookup" and s.by == ""
    repair = [c for c in calls if "Say which column" in c][-1]
    assert "Failed check" in field(repair, "feedback")


def test_no_accepted_type_falls_back_to_lookup():
    s = run("How much does qelvorin change pain score?")
    assert s.type == "lookup" and sum("Say what kind of answer" in c for c in calls) >= 2   # repeats are cached


def test_a_which_question_over_named_options_is_not_effect() -> None:
    q = "After one term, which raises reading scores more, Pathway Reading or phonics drills?"
    assert build.asks_which(q) and not build.asks_which("Is Pathway Reading's score higher than phonics drills'?")
    assert build.type_problem("effect", ["Pathway Reading", "phonics drills"], "reading score", q)
    assert build.type_problem("best", ["Pathway Reading", "phonics drills"], "reading score", q) == ""
    assert build.type_problem("effect", ["Pathway Reading", "phonics drills"], "reading score",
                              "Does Pathway Reading raise scores more than phonics drills, which are older?") == ""
