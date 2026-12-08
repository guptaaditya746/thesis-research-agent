"""evqa/answer: lookup table with columns, best per group, tie, not reported, direction, canonical cell values."""
from __future__ import annotations

from evqa.answer import canon
from evqa.contracts import Name
from evqa.norm import PP
from evqa.tests.cellrows import row as crow, run, spec

MET = "adults with type 2 diabetes on metformin"
NEW = "adults with newly diagnosed type 2 diabetes, no prior drug"
BREN, KAV = Name(label="brenoxalin"), Name(label="kavolemin")
HBA1C = Name(label="HbA1c change")


def row(subject, value, dose, time, group=MET, paper="P1", ok=True, dropped=None):
    return crow(subject, value, {"amount": dose, "time": time, "population": group}, paper=paper, unit=PP,
                comparator="placebo", ok=ok, dropped=dropped, quote=f"| {dose} | {time} | {value} |")


ROWS = [row("brenoxalin", "-0.57", "10 mg daily", "week 24"),
        row("brenoxalin", "-0.72", "20 mg daily", "week 12"),
        row("brenoxalin", "-0.78", "20 mg", "24 weeks"),
        row("brenoxalin", "-0.91", "40 mg daily", "week 24"),
        row("brenoxalin", "-0.78", "20 mg daily", "week 36", paper="P2"),
        row("brenoxalin", "-0.99", "20 mg daily", "week 24", group=NEW, paper="P4"),
        row("brenoxalin", "-1.16", "40 mg daily", "week 24", group=NEW, paper="P4"),
        row("kavolemin", "-0.58", "5 mg daily", "week 24", paper="P3"),
        row("kavolemin", "-0.64", "10 mg daily", "week 24", paper="P3"),
        row("brenoxalin", "-5.00", "20 mg daily", "week 52", paper="P2", ok=False),            # quote check failed
        row("brenoxalin", "-9.00", "20 mg daily", "week 52", paper="P2", dropped="other measure")]


def test_canonical_amounts_and_names():
    assert canon.value("ordered", "week 24") == canon.value("ordered", "24 weeks") == canon.value("ordered", "24-week")
    assert canon.value("number", "20 mg daily") == canon.value("number", "20mg")
    assert canon.value("name", NEW) != canon.value("name", MET)
    assert canon.sort_key("ordered", "12 weeks") < canon.sort_key("ordered", "36 weeks") \
        < canon.sort_key("ordered", "12 months")


def test_lookup_table_has_the_columns_and_fixed_amount_only():
    s = spec("lookup", [BREN], HBA1C, fixed={"amount": "20 mg"}, open_=["time", "population"])
    ans = run(s, ROWS)
    assert ans.columns == ["time", "population"] and not ans.not_reported
    got = sorted((canon.value("ordered", a.cells["time"]), a.cells["population"], a.value) for a in ans.table)
    assert len(got) == 4 and {a.value for a in ans.table} == {"-0.72", "-0.99", "-0.78"}
    assert all(9 not in a.rows and 10 not in a.rows for a in ans.table)     # unchecked and dropped rows are skipped
    assert "4 value(s)" in ans.sentence


def test_lookup_same_cells_same_value_share_a_row_different_values_stay():
    extra = [row("brenoxalin", "-0.78", "20 mg", "week 24", paper="P9"),
             row("brenoxalin", "-0.70", "20 mg", "week 24", paper="P8")]
    s = spec("lookup", [BREN], HBA1C, fixed={"amount": "20 mg", "population": MET, "time": "24 weeks"})
    ans = run(s, ROWS + extra)
    assert sorted(a.value for a in ans.table) == ["-0.70", "-0.78"]
    assert next(a for a in ans.table if a.value == "-0.78").rows == [2, 11]


def test_lookup_nothing_found_is_not_reported():
    s = spec("lookup", [Name(label="veloranide")], HBA1C)
    ans = run(s, ROWS)
    assert ans.not_reported and ans.sentence == "Not reported in the papers." and ans.table == []


def test_best_amount_of_one_subject_lower_is_better():
    s = spec("best", [BREN], HBA1C, fixed={"time": "24 weeks", "population": MET}, open_=["amount"],
             higher_is_better=False, by="amount")
    ans = run(s, ROWS)
    assert len(ans.groups) == 1
    g = ans.groups[0]
    assert (g.status, g.winner, g.margin) == ("winner", "40 mg daily", "0.13")
    assert [e["candidate"] for e in g.ranking] == ["40 mg daily", "20 mg", "10 mg daily"]


def test_best_direction_higher_is_better_flips_the_winner():
    s = spec("best", [BREN], HBA1C, fixed={"time": "24 weeks", "population": MET}, open_=["amount"],
             higher_is_better=True, by="amount")
    assert run(s, ROWS).groups[0].winner == "10 mg daily"


def test_best_subjects_split_by_a_question_column():
    s = spec("best", [BREN, KAV], HBA1C, fixed={"time": "24 weeks"}, open_=["population"],
             higher_is_better=False)
    ans = run(s, ROWS)
    by = {g.group["population"]: g for g in ans.groups}
    assert set(by) == {MET, NEW}
    assert (by[MET].status, by[MET].winner, by[MET].margin) == ("winner", "brenoxalin", "0.27")
    assert (by[NEW].status, by[NEW].missing) == ("not_reported", ["kavolemin"])
    assert "not reported for kavolemin" in ans.sentence and "brenoxalin" in ans.sentence


def test_best_tie_when_margin_is_within_rounding():
    rows = [row("brenoxalin", "-0.91", "40 mg", "week 24"), row("kavolemin", "-0.90", "10 mg", "week 24"),
            row("kavolemin", "-0.9", "20 mg", "week 24")]
    s = spec("best", [BREN, KAV], HBA1C, higher_is_better=False)
    g = run(s, rows).groups[0]
    assert g.status == "tie" and g.winner is None and g.margin == "0.01"


def test_best_with_no_rows_is_not_reported():
    s = spec("best", [BREN, KAV], HBA1C, fixed={"time": "100 weeks"}, higher_is_better=False)
    ans = run(s, ROWS)
    assert ans.not_reported and ans.groups == []
