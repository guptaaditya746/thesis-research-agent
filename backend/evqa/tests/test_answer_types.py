"""evqa/answer for effect, trend, list, conflicts (any type) and near misses that must come out "not reported".
Hand-made rows with typed cells, links by code, no LLM."""
from __future__ import annotations

from evqa.contracts import Answer, Name
from evqa.norm import PP
from evqa.tests.cellrows import row as crow, run, spec

MET = "adults with type 2 diabetes on metformin"
A, B = Name(label="drug-a"), Name(label="drug-b")
M = Name(label="HbA1c change")


def row(subject, value, dose="10 mg", time="week 24", group=MET, paper="P1", comparator="placebo", ok=True):
    return crow(subject, value, {"amount": dose, "time": time, "population": group}, paper=paper, unit=PP,
                comparator=comparator, ok=ok, quote=f"{subject} {dose} {time}: {value}")


def sp(qtype, subjects, **kw):
    return spec(qtype, subjects, M, **kw)


# ---------------------------------------------------------------- effect
def test_effect_head_to_head_rows_give_the_difference_and_verdict():
    rows = [row("drug-a", "-0.30", comparator="drug-b 10 mg", paper="P1"),
            row("drug-b", "0.25", comparator="drug-a", paper="P2", time="week 52"),     # B vs A: sign flipped
            row("drug-a", "-0.01", comparator="drug-b", paper="P3", time="week 12")]    # within rounding
    ans = run(sp("effect", [A, B], higher_is_better=False, open_=["time"]), rows)
    got = {e.group["paper"]: (e.basis, e.difference, e.verdict) for e in ans.effects}
    assert got == {"P1": ("head_to_head", "-0.30", "drug-a better"),
                   "P2": ("head_to_head", "-0.25", "drug-a better"),
                   "P3": ("head_to_head", "-0.01", "no clear difference")}
    assert not ans.not_reported and "drug-a better" in ans.sentence


def test_effect_both_against_the_same_comparator_best_value_each():
    rows = [row("drug-a", "-0.80", paper="P1"), row("drug-a", "-1.00", paper="P1", group="x"),
            row("drug-b", "-0.70", paper="P2"),
            row("drug-b", "-0.60", paper="P2", time="week 52")]          # A has no week 52 row
    ans = run(sp("effect", [A, B], higher_is_better=False, open_=["time"]), rows)
    (e,) = ans.effects
    assert (e.basis, e.a_value, e.b_value, e.difference, e.verdict) == ("same_comparator", "-1.00", "-0.70",
                                                                         "-0.30", "drug-a better")
    assert e.group["comparator"] == "placebo" and e.papers == ["P1", "P2"]


def test_effect_two_subjects_with_the_same_cells_and_no_comparator():
    rows = [row("drug-a", "0.50", comparator=None), row("drug-b", "0.40", comparator=None, paper="P2")]
    ans = run(sp("effect", [A, B], higher_is_better=True, open_=["time"]), rows)
    (e,) = ans.effects
    assert (e.basis, e.difference, e.verdict) == ("same_settings", "0.10", "drug-a better")


def test_effect_against_placebo_takes_each_row_as_reported():
    rows = [row("drug-a", "-0.60", paper="P1"), row("drug-a", "0.05", paper="P2")]
    ans = run(sp("effect", [A], comparator=Name(label="placebo"), higher_is_better=False), rows)
    assert [(e.basis, e.b, e.verdict) for e in ans.effects] == [("vs_comparator", "placebo", "drug-a better"),
                                                                 ("vs_comparator", "placebo", "placebo better")]


def test_effect_with_one_side_missing_is_not_reported():
    ans = run(sp("effect", [A, B], higher_is_better=False), [row("drug-a", "-0.80")])
    assert ans.not_reported and ans.effects == [] and "for drug-b" in ans.sentence


# ---------------------------------------------------------------- trend
def test_trend_over_time_orders_points_and_names_the_direction():
    rows = [row("drug-a", "-0.9", time="week 52"), row("drug-a", "-0.5", time="week 12"),
            row("drug-a", "-0.8", time="6 months"),
            row("drug-a", "-0.4", time="week 12", group="drug-naive adults", paper="P2"),
            row("drug-a", "-0.4", time="week 24", group="drug-naive adults", paper="P2")]
    ans = run(sp("trend", [A], fixed={"amount": "10 mg"}, by="time", open_=["time", "population"]), rows)
    by = {s.group["population"]: s for s in ans.trend}
    assert [p["at"] for p in by[MET].points] == ["week 12", "6 months", "week 52"]
    assert by[MET].direction == "decreasing" and by["drug-naive adults"].direction == "flat"
    assert "decreasing" in ans.sentence


def test_trend_over_amount_mixed_and_one_point():
    rows = [row("drug-a", "-0.5", dose="5 mg"), row("drug-a", "-0.9", dose="10 mg"), row("drug-a", "-0.6", dose="20 mg"),
            row("drug-a", "-0.7", dose="10 mg", group="drug-naive adults", paper="P2")]
    ans = run(sp("trend", [A], fixed={"time": "24 weeks"}, by="amount", open_=["amount", "population"]), rows)
    by = {s.group["population"]: s.direction for s in ans.trend}
    assert by == {MET: "mixed", "drug-naive adults": "one point"}


def test_trend_with_two_papers_disagreeing_at_one_point_is_unclear_and_a_conflict():
    rows = [row("drug-a", "-0.5", time="week 12"), row("drug-a", "-0.9", time="week 24"),
            row("drug-a", "-0.3", time="week 24", paper="P2")]
    ans = run(sp("trend", [A], by="time", open_=["time"]), rows)
    (s,) = ans.trend
    assert s.direction == "unclear" and "week 24" in s.note
    assert len(ans.conflicts) == 1 and "disagree" in ans.sentence


# ---------------------------------------------------------------- list
def test_list_gives_each_paper_with_rows_quotes_and_design():
    rows = [row("drug-a", "-0.5", paper="P2", dose="20 mg"), row("drug-a", "-0.4", paper="P1"),
            row("drug-a", "-0.6", paper="P1", dose="20 mg daily", time="week 52"),
            row("drug-b", "-0.6", paper="P3")]
    ans = run(sp("list", [A], open_=["amount", "time"]).model_copy(
        update={"measure": Name(label="", known=False)}), rows)
    assert [p.paper for p in ans.papers] == ["P1", "P2"]
    p1 = ans.papers[0]
    assert p1.rows == [1, 2] and p1.design["amount"] == ["10 mg", "20 mg daily"]
    assert p1.design["time"] == ["week 24", "week 52"]
    assert len(p1.quotes) == 2 and ans.sentence.startswith("2 papers report drug-a")


def test_list_without_a_subject_lists_the_subjects_in_the_fixed_group():
    rows = [row("drug-a", "-0.5", paper="P1"), row("drug-b", "-0.4", paper="P2", group="drug-naive adults")]
    ans = run(sp("list", [], fixed={"population": MET}), rows)
    assert [p.paper for p in ans.papers] == ["P1"] and ans.items == ["drug-a"]


# ---------------------------------------------------------------- conflict (any type)
def test_lookup_flags_two_papers_that_disagree_beyond_rounding_and_keeps_both():
    rows = [row("drug-a", "-0.78", paper="P1"), row("drug-a", "-0.52", paper="P2"),
            row("drug-a", "-0.77", paper="P3", time="week 12"), row("drug-a", "-0.78", paper="P4", time="week 12")]
    ans = run(sp("lookup", [A], fixed={"amount": "10 mg"}, open_=["time"]), rows)
    (c,) = ans.conflicts
    assert c.cells["time"] == "week 24" and c.spread == "0.26" and c.step == "0.01"
    assert [v["paper"] for v in c.values] == ["P1", "P2"]
    assert {a.value for a in ans.table if a.cells["time"] == "week 24"} == {"-0.78", "-0.52"}
    assert "disagree" in ans.sentence and "P1" in ans.sentence and "P2" in ans.sentence


def test_values_within_rounding_are_not_a_conflict_and_old_json_stays_the_same():
    rows = [row("drug-a", "-0.78", paper="P1"), row("drug-a", "-0.8", paper="P2")]
    ans = run(sp("lookup", [A], open_=["time"]), rows)
    assert ans.conflicts == []
    dumped = ans.model_dump_json()
    assert all(k not in dumped for k in ('"conflicts"', '"effects"', '"trend"', '"papers"'))
    assert Answer.model_validate_json(dumped) == ans


# ---------------------------------------------------------------- near miss / absent -> not reported
def test_near_miss_amount_or_group_is_not_used_to_answer():
    rows = [row("drug-a", "-0.5", dose="20 mg"), row("drug-a", "-0.9", dose="40 mg")]
    for qtype in ("lookup", "trend", "list"):
        ans = run(sp(qtype, [A], fixed={"amount": "30 mg"}, open_=["time"], by="time" if qtype == "trend" else ""),
                  rows)
        assert ans.not_reported and ans.table == [] and ans.sentence == "Not reported in the papers.", qtype
    ans = run(sp("lookup", [A], fixed={"population": "elderly adults with type 2 diabetes"}), rows)
    assert ans.not_reported
    ans = run(sp("effect", [A], comparator=Name(label="placebo"), fixed={"time": "16 weeks"}), rows)
    assert ans.not_reported and ans.effects == []
