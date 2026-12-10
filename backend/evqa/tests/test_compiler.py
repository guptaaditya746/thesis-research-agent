"""Evidence compiler prototype (evqa/compiler): the code-only parts. No model call; made-up crops and materials data.

Covers the source grid (offsets, empty cells, spread, irregular rows), the status rules of bind.py with a fake
model, and the evidence obligations of execute.py: an omitted or unconfirmed rival blocks an argmax, a lower one
does not; ties; units; a missing endpoint; a value worked out from a stated gap; bounded and unbounded absence.
"""
from __future__ import annotations

import json
from decimal import Decimal

from evqa.compiler import bind as B
from evqa.compiler import execute as X
from evqa.compiler import source as S
from evqa.compiler.calls import Meter
from evqa.compiler.locate import Index
from evqa.compiler.pipeline import answer_question
from evqa.compiler.spec import Need, Spec, problems

PAPER = """# Field report

## Results

**Table 1.** Grain yield (t/ha) by soil. Best value per column in bold.

| Variety | clay | sand |
|:---|---:|---:|
| Kora (irrigated) | **6.1 ± 0.2** | 4.9 |
| Mira | 5.5 | – |
| Tavi | 7.0 | 5.2 |

In 2019 Kora yielded 6.1 t/ha on clay [4]. Mira stays 0.6 t/ha below Kora on clay.

| Alloy | strength |
|:---|---:|
| A | 312 MPa |
| B | n.d. | extra |
"""


def doc() -> S.Doc:
    return S.read_paper("F1", PAPER)


def test_grid_keeps_offsets_labels_and_empty_cells() -> None:
    d = doc()
    assert S.check(d) == []
    t = d.regions["F1/T1"]
    assert t.caption.raw.startswith("**Table 1.**") and t.regular
    assert [t.header(c) for c in t.columns] == ["clay", "sand"]
    assert t.labels["r1"].raw == "Kora (irrigated)"
    v = t.cells["r1", "c1"]
    assert (v.value, v.shown, v.spread, v.marked) == (Decimal("6.1"), "6.1", "0.2", True)
    assert PAPER[v.part.start:v.part.end] == "**6.1 ± 0.2**"
    assert ("r2", "c2") in t.blank and ("r2", "c2") not in t.cells


def test_irregular_table_and_units_are_flagged() -> None:
    t = doc().regions["F1/T2"]
    assert not t.regular                                  # a row with an extra cell
    assert t.cells["r1", "c1"].unit == "MPa" and ("r2", "c1") in t.unread


def test_text_numbers_skip_citations_and_keep_offsets() -> None:
    x = next(r for r in doc().regions.values() if r.kind == "text" and "2019" in r.raw)
    shown = [v.shown for v in x.numbers.values()]
    assert shown == ["2019", "6.1", "0.6"]                # "[4]" is a citation mark
    assert all(PAPER[v.part.start:v.part.end] == v.part.raw for v in x.numbers.values())


def test_spec_checks() -> None:
    q = "By how much does yield move between clay and sand?"
    ok = {"operation": "difference", "needs": [{"id": "q1", "role": "measure", "text": "yield", "quote": "yield"}],
          "vary": {"what": "soil", "options": [{"id": "o1", "text": "clay", "quote": "clay"},
                                               {"id": "o2", "text": "sand", "quote": "sand"}]}}
    assert problems(ok, q) == []
    bad = json.loads(json.dumps(ok))
    bad["vary"]["options"].pop()
    bad["needs"][0]["quote"] = "protein"
    got = problems(bad, q)
    assert any("not copied from the question" in p for p in got) and any("two options" in p for p in got)


# ------------------------------------------------------------------ records for execute
def rec(rid: str, value: str, name: str = "", unit: str = "", region: str = "F1/T1", gap: bool = False,
        **status: str) -> B.Record:
    v = S.Value(S.Part(value, 0, len(value)), Decimal(value), value, unit=unit)
    return B.Record(rid, region, "F1", "cell", v, {"caption": "", "column": "", "row": name}, name=name, gap=gap,
                    status=status)


def spec(op: str, options: list[str] | None = None, direction: str | None = None, position: int = 1) -> Spec:
    needs = [Need("q1", "measure", "yield"), Need("q2", "condition", "clay soil")]
    opts = [Need(f"o{i}", "option", o) for i, o in enumerate(options or [], 1)]
    return Spec("q", op, needs, "variety", opts, direction, position)


BOUNDED = X.Scope(inspected=["F1/T1"])
OPEN = X.Scope(inspected=["F1/T1"], uninspected=["F2/T1"])


def test_argmax_needs_the_whole_candidate_set() -> None:
    kora = rec("a", "6.1", "Kora", q1="same", q2="same")
    mira = rec("b", "5.5", "Mira", q1="same", q2="same")
    res = X.run(spec("extreme", direction="higher"), [kora, mira], BOUNDED)
    assert (res.status, res.answer["winner"]) == ("answered", "Kora")
    # the same two values, but a third candidate of the source is higher and its soil is not confirmed
    tavi = rec("c", "7.0", "Tavi", q1="same", q2="silent")
    res = X.run(spec("extreme", direction="higher"), [kora, mira, tavi], BOUNDED)
    assert res.status == "not_established" and "Tavi" in res.sentence
    # an unconfirmed candidate below the winner cannot change it
    low = rec("d", "4.0", "Tavi", q1="same", q2="silent")
    assert X.run(spec("extreme", direction="higher"), [kora, mira, low], BOUNDED).status == "answered"
    # a candidate the source states for another soil is out, however high
    out = rec("e", "9.9", "Tavi", q1="same", q2="different")
    assert X.run(spec("extreme", direction="higher"), [kora, mira, out], BOUNDED).answer["winner"] == "Kora"
    # regions of the scope not read: the ranking holds for the read sources only
    assert X.run(spec("extreme", direction="higher"), [kora, mira], OPEN).status == "qualified"


def test_runner_up_tie_and_units() -> None:
    a, b, c = (rec("a", "6.1", "Kora", q1="same", q2="same"), rec("b", "5.5", "Mira", q1="same", q2="same"),
               rec("c", "5.5", "Tavi", q1="same", q2="same"))
    assert X.run(spec("extreme", direction="higher", position=2), [a, b, c], BOUNDED).status == "tie"
    assert X.run(spec("extreme", direction="higher", position=2), [a, b], BOUNDED).answer["winner"] == "Mira"
    assert X.run(spec("extreme", direction="higher", position=3), [a, b], BOUNDED).status == "not_established"
    pct = rec("d", "70", "Tavi", unit="%", q1="same", q2="same")
    res = X.run(spec("extreme", direction="higher"), [a, pct], BOUNDED)
    assert res.status == "not_established" and "units" in res.sentence


def test_unreadable_cell_blocks_a_ranking() -> None:
    a, b = rec("a", "6.1", "Kora", q1="same", q2="same"), rec("b", "5.5", "Mira", q1="same", q2="same")
    scope = X.Scope(inspected=["F1/T1"], unread_cells=["F1/T1:r3,c1"])
    assert X.run(spec("extreme", direction="higher"), [a, b], scope).status == "not_established"


def test_named_best_and_difference_need_every_endpoint() -> None:
    sp = spec("extreme", ["Kora", "Mira"], "higher")
    kora = rec("a", "6.1", "Kora", q1="same", q2="same", o1="same", o2="different")
    res = X.run(sp, [kora], BOUNDED)
    assert res.status == "not_established" and "Mira: no value found" in res.sentence
    mira_open = rec("b", "6.5", "Mira", q1="same", q2="silent", o1="different", o2="same")
    res = X.run(sp, [kora, mira_open], BOUNDED)
    assert res.status == "not_established" and "not stated" in res.sentence
    mira = rec("c", "5.5", "Mira", q1="same", q2="same", o1="different", o2="same")
    assert X.run(sp, [kora, mira], BOUNDED).answer["winner"] == "Kora"
    diff = X.run(spec("difference", ["Kora", "Mira"]), [kora, mira], BOUNDED)
    assert (diff.status, diff.answer["change"]) == ("answered", "-0.6")
    assert X.run(spec("difference", ["Kora", "Mira"]), [kora], BOUNDED).status == "not_established"
    far = rec("d", "5.5", "Mira", region="F2/T1", q1="same", q2="same", o1="different", o2="same")
    assert X.run(spec("difference", ["Kora", "Mira"]), [kora, far], BOUNDED).status == "qualified"


def test_value_from_a_stated_gap() -> None:
    sp = spec("extreme", ["Kora", "Mira"], "higher")
    kora = rec("a", "6.1", "Kora", q1="same", q2="same", o1="same", o2="different")
    gap = rec("g", "0.6", "Mira", gap=True, q1="same", q2="same", o1="different", o2="same")
    gap.than, gap.sign = "Kora", "below"
    res = X.run(sp, [kora, gap], BOUNDED)
    assert res.status == "answered" and res.answer["values"] == {"Kora": "6.1", "Mira": "5.5"}
    derived = res.records["g~a"]
    assert derived.kind == "derived" and derived.basis == ["g", "a"]
    gap.sign = ""                                         # direction not stated: the gap alone gives no value
    assert X.run(sp, [kora, gap], BOUNDED).status == "not_established"


def test_lookup_and_the_kinds_of_nothing() -> None:
    sp = Spec("q", "lookup", [Need("q1", "measure", "yield"), Need("q2", "thing", "Kora"),
                              Need("q3", "condition", "clay soil")])
    hit = rec("a", "6.1", q1="same", q2="same", q3="same")
    assert X.run(sp, [hit], BOUNDED).answer == {"values": ["6.1"]}
    two = rec("b", "6.4", q1="same", q2="same", q3="same")
    assert X.run(sp, [hit, two], BOUNDED).status == "several"
    silent = rec("c", "6.1", q1="same", q2="same", q3="silent")
    assert X.run(sp, [silent], BOUNDED).status == "not_established"          # found, soil not stated
    disputed = rec("d", "6.1", q1="same", q2="same", q3="disputed")
    assert X.run(sp, [disputed], BOUNDED).status == "not_established"
    other = rec("e", "4.9", q1="same", q2="same", q3="different")
    res = X.run(sp, [other], BOUNDED)
    assert res.status == "not_reported" and "4.9" in res.sentence            # every scope region read: absence
    assert X.run(sp, [other], OPEN).status == "not_found"                    # regions left unread: no absence claim
    about_another = rec("f", "5.5", q1="same", q2="silent", q3="same")       # the source does not say it is Kora
    assert X.run(sp, [about_another], BOUNDED).status == "not_reported"


def test_list_keeps_unconfirmed_names_apart() -> None:
    sp = Spec("q", "list", [Need("q1", "measure", "yield"), Need("q2", "condition", "clay soil")], "variety")
    res = X.run(sp, [rec("a", "6.1", "Kora", q1="same", q2="same"), rec("b", "5.5", "Mira", q1="same", q2="silent")],
                BOUNDED)
    assert res.answer == {"items": ["Kora"], "possible": ["Mira"]}


# ------------------------------------------------------------------ bind status rules and the loop, fake model
def fake(replies: dict[str, list[dict]]):
    def ask(step: str, prompt: str) -> str:
        return json.dumps(replies[step].pop(0))
    return ask


def test_bind_takes_values_from_the_grid_and_compares_two_readings() -> None:
    d = doc()
    sp = Spec("q", "lookup", [Need("q1", "measure", "grain yield"), Need("q2", "thing", "variety Kora"),
                              Need("q3", "condition", "clay soil")])
    gen = {"relevant": True, "judgments": [["q1", "caption", "same", "Grain yield"], ["q2", "r1", "same", "Kora"],
                                           ["q2", "r2", "different", "Mira"], ["q2", "r3", "different", "Tavi"],
                                           ["q3", "c1", "same", "clay"], ["q3", "c2", "different", "sand"]],
           "names": [], "misread": ""}
    parts = ["caption", "c1", "c2", "r1", "r2", "r3"]
    truth = {"q1": {"caption": "same"}, "q2": {"r1": "same", "r2": "different", "r3": "different"},
             "q3": {"c1": "same", "c2": "different"}}
    n, verdicts = 0, []
    for need in ("q1", "q2", "q3"):
        for p in parts:
            n += 1
            verdicts.append([n, truth[need].get(p, "silent")])
    verdicts[9][1] = "silent"                             # the checker misses "Kora" in r1 (pair 10: q2 at r1)
    referee = {"verdicts": [[1, "same", "Kora"]]}
    meter = Meter("t", ask=fake({"bind": [gen], "check": [{"verdicts": verdicts}], "referee": [referee]}))
    out = B.bind_table(sp, d.regions["F1/T1"], meter)
    by = {r.id: r for r in out.records}
    hit = by["F1/T1:r1,c1"]
    assert hit.value.shown == "6.1" and hit.labels["row"] == "Kora (irrigated)"
    assert hit.status == {"q1": "same", "q2": "same", "q3": "same"}           # 2 of 3 readings say "same" for q2
    assert hit.readings["q2"] == ("same", "silent")
    assert by["F1/T1:r1,c2"].status["q3"] == "different" and by["F1/T1:r2,c1"].status["q2"] == "different"
    assert X.run(sp, out.records, BOUNDED).answer == {"values": ["6.1"]}


def test_loop_reads_the_source_table_not_the_retrieved_rows() -> None:
    """keep_rows imitates evidence built from retrieved rows: the highest row is withheld and the answer is wrong;
    without it the same replies give the right winner, because the candidates come from the source grid."""
    index = Index({"F1": doc()})
    read = {"operation": "extreme", "needs": [{"id": "q1", "role": "measure", "text": "grain yield", "quote": "grain yield"},
                                              {"id": "q2", "role": "condition", "text": "clay", "quote": "clay"}],
            "vary": {"what": "variety", "options": []}, "direction": "higher", "position": 1, "scope": ""}
    question = "Which variety has the highest grain yield on clay?"

    def replies(rows: list[str]) -> dict:
        gen = {"relevant": True, "judgments": [["q1", "caption", "same", "Grain yield"], ["q2", "c1", "same", "clay"],
                                               ["q2", "c2", "different", "sand"]],
               "names": [[r, {"r1": "Kora", "r2": "Mira", "r3": "Tavi"}[r]] for r in rows]}
        parts = ["caption", "c1", "c2", *rows]
        truth = {"q1": {"caption": "same"}, "q2": {"c1": "same", "c2": "different"}}
        verdicts = [[i * len(parts) + j + 1, truth[need].get(p, "silent")]
                    for i, need in enumerate(("q1", "q2")) for j, p in enumerate(parts)]
        return {"spec": [read], "bind": [gen], "check": [{"verdicts": verdicts}]}
    full = answer_question("t", question, index, Meter("t", ask=fake(replies(["r1", "r2", "r3"]))), given=["F1/T1"])
    assert (full["status"], full["answer"]["winner"]) == ("answered", "Tavi")
    assert len(full["considered"]) == 3
    cut = answer_question("t", question, index, Meter("t", ask=fake(replies(["r1", "r2"]))), given=["F1/T1"],
                          keep_rows={"F1/T1": {"r1", "r2"}})
    assert cut["answer"]["winner"] == "Kora"              # confidently wrong: the evidence was valid, not sufficient


def test_spec_refuses_a_need_that_repeats_an_option() -> None:
    q = "By how much does yield differ between 1,000 and 20,000 seeds per plot?"
    raw = {"operation": "difference",
           "needs": [{"id": "q1", "role": "measure", "text": "yield", "quote": "yield"},
                     {"id": "q2", "role": "condition", "text": "1,000 seeds per plot", "quote": "1,000"}],
           "vary": {"what": "seeds per plot", "options": [{"id": "o1", "text": "1,000", "quote": "1,000"},
                                                          {"id": "o2", "text": "20,000", "quote": "20,000"}]}}
    assert any("repeats option" in p for p in problems(raw, q))
    raw["needs"].pop()
    assert problems(raw, q) == []
