"""The directed prototype with a fake LM on a hand-made corpus: the agent stops once a finding is verified; a
rejected replay (question words instead of the source's) comes back with its reason and a corrected finding passes;
a condition the source never states stays unresolved and the answer says so; the budget is enforced by code."""
from __future__ import annotations

import json
import re

import pytest

from evqa import lm
from evqa.contracts import StepLLM
from evqa.directed import loop
from evqa.directed.tools import Corpus, check_finding, open_context
from evqa.find.passages import divide

PAPERS = {
    "A1": "# Corvan trial\n\n## Results\n\n**Table 2.** Grain yield on clay soil (t/ha).\n\n| Variety | Yield |\n"
          "|:---|---:|\n| Corvan (season dry) | 4.1 |\n| Corvan (season wet) | 5.3 |\n\nYields were higher when wet.\n",
    "A2": "# Alloy note\n\n## Results\n\nAlloy AX-3 reached a hardness of 212 HV in the first batch.\n",
}
CORPUS = Corpus(PAPERS, {p: divide(t) for p, t in PAPERS.items()})
calls: list[str] = []
SCRIPT: dict[str, list[dict]] = {}


def field(prompt: str, name: str) -> str:
    user = prompt.rsplit("[user]\n", 1)[-1].rsplit("\n\nRespond with", 1)[0]
    m = re.findall(rf"\[\[ ## {name} ## \]\]\n(.*?)(?=\n\n\[\[ ## |\Z)", user, re.DOTALL)
    return m[-1].strip() if m else ""


CHECKLISTS = {
    "What grain yield did Corvan give in the dry season?": {
        "subject": "Corvan", "measure": "grain yield", "conditions": [{"id": "c1", "text": "in the dry season"}],
        "operation": "lookup", "candidates": [], "direction": ""},
    "How hard was alloy AX-3 after tempering?": {
        "subject": "alloy AX-3", "measure": "hard", "conditions": [{"id": "c1", "text": "after tempering"}],
        "operation": "lookup", "candidates": [], "direction": ""},
}


def fake(prompt: str) -> str:
    calls.append(prompt)
    q = field(prompt, "question")
    if "List what an answer" in prompt:
        return json.dumps({"checklist": CHECKLISTS[q]})
    if "Choose the one next step" in prompt:
        return json.dumps(SCRIPT[q].pop(0))
    if "Check one finding" in prompt:
        src, f = field(prompt, "source"), json.loads(field(prompt, "finding"))
        out = [{"part": "value", "supported": f["value"] in src, "reason": "fake"}]
        out += [{"part": c["id"], "supported": c["value"] in src, "reason": "fake: not in source"}
                for c in f["conditions"]]
        return json.dumps({"verdicts": out})
    raise AssertionError(prompt[:200])


@pytest.fixture(autouse=True)
def fake_lm(tmp_path, monkeypatch):
    monkeypatch.setattr(lm, "CACHE_FILE", tmp_path / "cache.jsonl")
    monkeypatch.setattr(lm, "_caches", {})
    calls.clear()


def run(question: str, script: list[dict], seed=None, budget=12):
    SCRIPT[question] = script
    return loop.answer_question({"qid": "Q", "question": question}, "agent", CORPUS,
                                lm.make_lm(StepLLM(backend="claude", model="fake"), ask=fake), budget, seed=seed)


def act(action, **kw):
    return {"action": action, "terms": kw.get("terms", []), "ref": kw.get("ref", ""),
            "finding": kw.get("finding"), "reason": "fake"}


TABLE = "A1:0"
GOOD = {"subject": "Corvan", "measure": "Grain yield", "value": "4.1", "value_ref": TABLE,
        "value_quote": "| Corvan (season dry) | 4.1 |",
        "conditions": [{"id": "c1", "value": "season dry", "ref": TABLE, "quote": "| Corvan (season dry) | 4.1 |"}]}


def test_refs_and_quotes_are_checked_by_code():
    assert [p.kind for p in CORPUS.passages["A1"]][0] == "table"      # the bold caption stays with the table
    text, windows = open_context(CORPUS, TABLE)
    assert "**Table 2.**" in text and windows
    bad = {**GOOD, "conditions": [{**GOOD["conditions"][0], "value": "dry season period"}]}
    assert check_finding(CORPUS, bad, ["c1"], {TABLE: windows})["c1"] == "value is not copied from the quote"
    assert check_finding(CORPUS, GOOD, ["c1"], {})["value"] == "value_ref was not opened"


def test_easy_lookup_is_verified_and_the_agent_stops():
    q = "What grain yield did Corvan give in the dry season?"
    res = run(q, [act("search", terms=["Corvan", "grain yield"]), act("open_context", ref=TABLE),
                  act("submit_finding", finding=GOOD), act("stop")])
    assert res["answer"]["status"] == "answered" and res["answer"]["values"][0]["value"] == "4.1"
    assert res["record"]["open_requirements"] == [] and res["trace"][-1]["action"] == "stop"
    assert res["calls"] == 1 + 4 + 1          # checklist, 4 agent steps, 1 verifier call


def test_a_rejected_replay_returns_its_reason_and_a_corrected_finding_passes():
    q = "What grain yield did Corvan give in the dry season?"
    seed = {**GOOD, "conditions": [{"id": "", "text_in_question": "dry season", "value": "dry season period",
                                     "ref": TABLE, "quote": "| Corvan (season dry) | 4.1 |"}]}
    res = run(q, [act("submit_finding", finding=GOOD), act("stop")], seed=seed)
    replay = [t for t in res["trace"] if t["action"] == "replay_submit"][0]
    assert replay["result"]["c1"] == {"status": "rejected", "reason": "value is not copied from the quote"}
    agent_prompt = [c for c in calls if "Choose the one next step" in c][0]
    assert "value is not copied from the quote" in field(agent_prompt, "record")
    assert res["answer"]["status"] == "answered"


def test_a_condition_the_source_never_states_stays_unresolved():
    q = "How hard was alloy AX-3 after tempering?"
    f = {"subject": "Alloy AX-3", "measure": "hardness", "value": "212", "value_ref": "A2:0",
         "value_quote": "Alloy AX-3 reached a hardness of 212 HV", "conditions": []}
    res = run(q, [act("open_context", ref="A2:0"), act("submit_finding", finding=f),
                  act("search", terms=["tempering"]), act("stop")])
    ans = res["answer"]
    assert ans["status"] == "unresolved" and "after tempering" in ans["sentence"] and "212" in ans["sentence"]


def test_the_budget_is_enforced_by_code():
    q = "What grain yield did Corvan give in the dry season?"
    res = run(q, [act("search", terms=["Corvan"]) for _ in range(10)], budget=4)
    assert res["calls"] == 4 and res["stopped"] == "call budget used up"
