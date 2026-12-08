"""S4 Spec step with a fake LM: code keeps only question substrings, unknown names get no synonyms, typed columns
and open points follow the question and the intent card, the dialogue stops at 3 questions."""
from __future__ import annotations

import ast
import json
import re

import pytest

from evqa import lm
from evqa.contracts import RunConfig, Spec
from evqa.paths import BACKEND_EVQA
from evqa.spec import advisor_score, build
from evqa.spec import run as spec_run

CARD = {
    "time": "Show every time point reported, one per row.",
    "population": "Show every patient group, kept apart.",
    "amount": "Show every dose.",
    "measure_variant": "The change from the start of the trial compared with placebo (the mean difference).",
    "other_names": "I know no other names. Use the names in the question.",
}
KNOWN = {"HbA1c": "Glycated haemoglobin: average blood sugar over about three months.",
         "body weight": "How heavy a person is."}
SYNONYMS = {"HbA1c": ["glycated haemoglobin", "A1c", "HbA1c", "fasting glucose"], "body weight": ["weight"]}


def q(qid: str, qtype: str, text: str, points: list[str]) -> dict:
    return {"qid": qid, "type": qtype, "question": text,
            "intent_card": [{"point": p, "label": p, "ask": "?", "answer": CARD[p]} for p in points]}


Q1 = q("Q1", "lookup", "How much does brenoxalin 20 mg lower HbA1c?",
       ["time", "population", "measure_variant", "other_names"])
Q2 = q("Q2", "lookup", "What does kavolemin do to body weight?",
       ["amount", "time", "population", "measure_variant", "other_names"])
Q3 = q("Q3", "best", "Which brenoxalin dose lowers HbA1c the most at 24 weeks in patients who already take metformin?",
       ["measure_variant", "other_names"])
Q4 = q("Q4", "best", "Which drug lowers HbA1c more at 24 weeks, brenoxalin or kavolemin?",
       ["amount", "population", "measure_variant", "other_names"])


def col(key: str, type_: str = "name", value: str = "", quote: str = "") -> dict:
    return {"key": key, "question": f"Which {key}?", "why": "It can vary.", "type": type_, "kind": "setting",
            "value": value, "quote": quote}


def field(prompt: str, name: str) -> str:
    """The value of input field `name` in the last user message DSPy rendered."""
    user = prompt.rsplit("[user]\n", 1)[-1].rsplit("\n\nRespond with", 1)[0]
    m = re.findall(rf"\[\[ ## {name} ## \]\]\n(.*?)(?=\n\n\[\[ ## |\Z)", user, re.DOTALL)
    return m[-1].strip() if m else ""


def fake(prompt: str, *, parse: dict | None = None) -> str:
    """A fake model: picks the task from the signature text and answers like a careful model would."""
    calls.append(prompt)
    if "List the columns of the table" in prompt:
        return json.dumps({"columns": parse[field(prompt, "question")]["columns"]})
    if "Read the subjects, the comparator and the measure" in prompt:
        parsed = parse[field(prompt, "question")]
        return json.dumps({key: parsed[key] for key in ("subjects", "comparator", "measure")})
    if "Say what kind of answer" in prompt:
        return json.dumps({"type": TYPES[field(prompt, "question")], "reason": "fake"})
    if "Say which column a best, trend or effect answer" in prompt:
        return json.dumps({"by": parse[field(prompt, "question")].get("by", ""), "new_key": "", "new_type": "",
                           "new_question": "", "reason": "fake"})
    if "Say whether you know this name" in prompt:
        name = field(prompt, "name")
        return json.dumps({"known": name in KNOWN, "definition": KNOWN.get(name, "")})
    if "List other names that mean exactly" in prompt:
        return json.dumps({"synonyms": SYNONYMS.get(field(prompt, "name"), [])})
    if "Check each candidate" in prompt:
        cands = json.loads(field(prompt, "candidates"))
        return json.dumps({"same": [c != "fasting glucose" for c in cands]})
    if "The user was asked for other names" in prompt:
        answer = field(prompt, "answer")
        return json.dumps({"names": ["BRX-233", "made-up-not-in-answer"] if "BRX-233" in answer else []})
    if "compares options" in prompt:
        return json.dumps({"higher_is_better": False, "reason": "lowers"})
    raise AssertionError(f"unexpected prompt: {prompt[:300]}")


calls: list[str] = []
TYPES = {x["question"]: x["type"] for x in (Q1, Q2, Q3, Q4)}   # the fake model's type; the record's type is not read
PARSE = {
    Q1["question"]: {"subjects": ["brenoxalin"], "comparator": "", "measure": "HbA1c",
                     "columns": [col("amount", "number", "20 mg", "brenoxalin 20 mg"), col("time", "ordered"),
                                 col("population")]},
    Q2["question"]: {"subjects": ["kavolemin", "Kavolemin"], "comparator": "", "measure": "body weight",
                     "columns": [col("amount", "number"), col("time", "ordered"), col("population")]},
    Q3["question"]: {"subjects": ["brenoxalin"], "comparator": "", "measure": "HbA1c", "by": "amount",
                     "columns": [col("amount", "number"), col("time", "ordered", "24 weeks", "at 24 weeks"),
                                 col("population", "name", "patients who already take metformin",
                                     "in patients who already take metformin")]},
    Q4["question"]: {"subjects": ["brenoxalin", "kavolemin", "metformin"], "comparator": "", "measure": "HbA1c",
                     "columns": [col("time", "ordered", "24 weeks", "at 24 weeks"), col("amount", "number"),
                                 col("population")]},   # metformin is not in Q4: dropped
}


@pytest.fixture(autouse=True)
def fake_lm(tmp_path, monkeypatch):
    monkeypatch.setattr(lm, "CACHE_FILE", tmp_path / "cache.jsonl")
    monkeypatch.setattr(lm, "_caches", {})
    monkeypatch.setattr(build, "make_lm", lambda cfg: lm.make_lm(cfg, ask=lambda t: fake(t, parse=PARSE)))
    calls.clear()


CFG = RunConfig()


def card_points(question: dict) -> list[str]:
    return [c["point"] for c in question["intent_card"]]


def fixed(s: Spec) -> dict[str, str]:
    return {d.key: d.fixed_value for d in s.fixed_dims()}


@pytest.mark.parametrize("question", [Q1, Q2, Q3, Q4], ids=["Q1", "Q2", "Q3", "Q4"])
def test_open_points_match_the_intent_card(question: dict) -> None:
    s = spec_run(question, CFG)
    assert [p.id for p in s.open_points] == card_points(question)
    assert s.sha256 and Spec.model_validate(s.model_dump()).seal().sha256 == s.sha256


def test_columns_are_typed_and_their_values_are_substrings_of_the_question() -> None:
    s1, s2, s3, s4 = (spec_run(x, CFG) for x in (Q1, Q2, Q3, Q4))
    assert fixed(s1) == {"amount": "20 mg"} and s1.dim("amount").type == "number"
    assert s1.columns == ["time", "population"]
    assert fixed(s2) == {} and [n.label for n in s2.subjects] == ["kavolemin"]       # duplicate dropped
    assert fixed(s3) == {"time": "24 weeks", "population": "patients who already take metformin"}
    assert s3.by == "amount" and s3.columns == ["amount"] and s3.higher_is_better is False
    assert [n.label for n in s4.subjects] == ["brenoxalin", "kavolemin"] and s4.by == ""   # invented one dropped
    assert fixed(s4) == {"time": "24 weeks"}
    assert s1.higher_is_better is None and s1.by == ""


def test_unknown_names_get_no_synonyms_and_known_ones_are_checked() -> None:
    s = spec_run(Q1, CFG)
    (drug,) = s.subjects
    assert drug.known is False and drug.synonyms == [] and drug.definition == ""
    assert s.measure.known and s.measure.synonyms == ["glycated haemoglobin", "A1c"]   # label and wrong one gone
    assert s.dialogue[0]["point"] == "other_names" and "brenoxalin" in s.dialogue[0]["ask"]


def test_at_most_three_questions_then_defaults() -> None:
    s = spec_run(Q2, CFG)
    src = {p.id: p.source for p in s.open_points}
    assert [t["point"] for t in s.dialogue] == ["other_names", "measure_variant", "amount"]
    assert src == {"amount": "card", "time": "default", "population": "default",
                   "measure_variant": "card", "other_names": "card"}
    assert {p.id: p.choice for p in s.open_points}["time"] == "all"


def test_presentation_mode_uses_the_hook_and_reads_user_names() -> None:
    asked = []

    def ask(point: str, text: str) -> str:
        asked.append(point)
        return "It is also called BRX-233." if point == "other_names" else "Only 24 weeks." if point == "time" \
            else "all of them"

    s = spec_run(Q1, RunConfig(mode="presentation"), ask)
    assert asked == ["other_names", "measure_variant", "time"]
    assert s.subjects[0].synonyms == ["BRX-233"]                                         # invented name dropped
    choices = {p.id: (p.choice, p.source) for p in s.open_points}
    assert choices["time"] == ("Only 24 weeks.", "user")
    assert s.columns == ["population"] and fixed(s)["time"] == "Only 24 weeks."


def test_presentation_without_hook_takes_defaults() -> None:
    s = spec_run(Q1, RunConfig(mode="presentation"))
    assert s.dialogue == [] and all(p.source == "default" for p in s.open_points)
    assert s.columns == ["time", "population"]


def test_rerun_makes_no_new_model_call() -> None:
    spec_run(Q4, CFG)
    n = len(calls)
    spec_run(Q4, CFG)
    assert len(calls) == n


def test_advisor_score() -> None:
    s = spec_run(Q1, CFG)
    got = advisor_score(s, {"names": ["brenoxalin", "glycated haemoglobin", "BRX-233"],
                            "slots": {"amount": "20 mg", "time": "all", "population": "only adults"}})
    assert got["names"]["missing"] == ["BRX-233"] and got["names"]["share"] == round(2 / 3, 4)
    assert list(got["slots"]["missing"]) == ["population"]
    assert got["share"] == round(4 / 6, 4)


def test_spec_reads_no_papers() -> None:
    """Independent advisor: no corpus papers, no seed, no scorer in the spec package."""
    for f in (BACKEND_EVQA / "spec").rglob("*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert node.module not in {"evqa.corpus", "evqa.paths"}, f
                assert not (node.module == "evqa" and any(a.name in {"corpus", "paths"} for a in node.names)), f
            if isinstance(node, ast.Import):
                assert not any(a.name.startswith(("evqa.corpus", "evqa.seed", "evqa.scoring", "thesis_scorer")) for a in node.names), f


def test_an_empty_reply_is_asked_again(monkeypatch) -> None:
    """Qwen can loop in its reasoning and return nothing; the step asks again (a new recorded attempt)."""
    seen: set[str] = set()

    def flaky(text: str) -> str:
        if "List other names that mean exactly" in text and "OtherNames" not in seen:
            seen.add("OtherNames")
            return ""
        return fake(text, parse=PARSE)

    monkeypatch.setattr(build, "make_lm", lambda cfg: lm.make_lm(cfg, ask=flaky))
    s = spec_run(Q2, CFG)
    assert s.measure.synonyms == ["weight"] and "OtherNames" in seen


def test_a_rejected_column_gets_one_repair_call_then_is_dropped(monkeypatch) -> None:
    question = "What does kavolemin do to body weight?"
    parse = {question: {**PARSE[question], "columns": [col("time", "ordered"),
                                                      col("population", "name", "older adults", "older adults")]}}
    monkeypatch.setattr(build, "make_lm", lambda cfg: lm.make_lm(cfg, ask=lambda t: fake(t, parse=parse)))
    s = spec_run(Q2, CFG)
    assert [d.key for d in s.dimensions] == ["time"]
    assert sum("List the columns of the table" in c for c in calls) == 2
