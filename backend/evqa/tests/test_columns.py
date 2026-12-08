"""Typed columns (docs/design/evqa-protocol.md): canon by type, the question's columns, cells, values given as a
difference, code link verdicts, and the answers that use them. Examples from two fields; no benchmark names."""
from __future__ import annotations

import json

from modelcall.dspy_lm import RecordedLM

from evqa.answer import canon
from evqa.answer import core as answer
from evqa.contracts import QUESTION, Dimension, Link, Name, Row, Setting, SettingSet, Spec, StdValue
from evqa.extract import anchor, cells, links
from evqa.extract.prompt import CellDraft
from evqa.spec import build
from evqa.spec.columns import by_problem, checked
from evqa.spec.prompts import DraftColumn


# ---------------------------------------------------------------- canon
def test_amounts_compare_by_number_and_unit() -> None:
    assert canon.same("ordered", "24 weeks", "week 24") is True
    assert canon.same("ordered", "24 weeks", "6 months") is False
    assert canon.same("number", "top 100 documents", "depth 100") is True
    assert canon.same("number", "50,000", "50k") is True
    assert canon.same("number", "100", "1000") is False
    assert canon.same("number", "100, 1000", "100") is None          # two numbers: the model decides
    assert canon.same("name", "CoralQA", "coralqa") is True
    assert canon.same("name", "CoralQA", "CoralQA test") is None     # a name written two ways: the model decides
    order = sorted(["50000", "1,000", "5k", "20000"], key=lambda v: canon.sort_key("ordered", v))
    assert order == ["1,000", "5k", "20000", "50000"]


# ---------------------------------------------------------------- spec columns
def test_question_columns_are_checked_by_code() -> None:
    q = "When re-ranking the top 50 candidates, what MRR@10 does OrbitRank reach on CoralQA?"
    got, errors = checked([
        DraftColumn(key="candidates_reranked", question="How many?", why="w", type="number", value="50",
                    quote="the top 50 candidates"),
        DraftColumn(key="collection", question="Which?", why="w", type="name", value="CoralQA", quote="on CoralQA"),
        DraftColumn(key="collection", question="Again?", why="w"),                       # repeated
        DraftColumn(key="amount", question="?", why="w", type="number", value="CoralQA", quote="on CoralQA"),
        DraftColumn(key="made_up", question="?", why="w", value="BeachNews", quote="on BeachNews"),   # not in it
    ], q)
    assert [d.key for d in got] == ["candidates_reranked", "collection"]
    assert got[0].type == "number" and got[0].fixed_value == "50"
    assert len(errors) == 3


def test_a_span_is_a_subject_or_a_setting_not_both() -> None:
    dims = [Dimension(key="event", question="?", why="w", fixed_value="RiverTask 2025", quote="the RiverTask 2025")]
    subjects, kept = build.settle(["team Delta", "RiverTask 2025"], "place", dims)
    assert subjects == ["team Delta"] and kept == dims
    subjects, kept = build.settle(["RiverTask 2025"], "place", dims)   # the only subject stays the subject
    assert subjects == ["RiverTask 2025"] and kept == []


def test_by_must_fit_the_question_type() -> None:
    dims = [Dimension(key="fine_tuning", question="?", why="w"),
            Dimension(key="time", question="?", why="w", type="ordered")]
    assert by_problem("effect", "fine_tuning", ["MinoDense"], False, dims) == ""
    assert by_problem("effect", "", ["MinoDense"], False, dims)            # one subject, nothing to compare
    assert by_problem("effect", "", ["A", "B"], False, dims) == ""
    assert by_problem("trend", "fine_tuning", ["A"], False, dims)          # a name column cannot order a trend
    assert by_problem("trend", "time", ["A"], False, dims) == ""
    assert by_problem("best", "", ["A"], False, dims)                      # one subject: the candidates are a column


def test_a_trend_follows_an_amount_the_question_names() -> None:
    dims = [Dimension(key="harvest_year", question="?", why="w", type="ordered"),
            Dimension(key="storage_days", question="?", why="w", type="ordered", quote="after 30 storage days")]
    q = "Do the studies agree on Corvan's grain yield on clay soil?"
    assert by_problem("trend", "harvest_year", ["Corvan"], False, dims, q, new="harvest_year")   # made up, not asked
    assert by_problem("trend", "harvest_year", ["Corvan"], False, dims, "How does yield change by harvest year?",
                      new="harvest_year") == ""
    assert by_problem("trend", "storage_days", ["Corvan"], False, dims, q) == ""   # read from the question earlier


# ---------------------------------------------------------------- cells
PAPER = ("| System | CoralQA (top 200) |\n|:---|---:|\n| OrbitRank (fine-tuned) | 0.412 |\n"
         "All runs re-rank the top 200 candidates. Prior work used 700 candidates.")
COLS = [Dimension(key="collection", question="?", why="w", fixed_value="CoralQA", quote="on CoralQA"),
        Dimension(key="candidates", question="?", why="w", type="number"),
        Dimension(key="fine_tuning", question="?", why="w")]


def test_cells_are_quote_checked() -> None:
    idx = anchor.Index(PAPER)
    got, fails = cells.check_cells([
        CellDraft(column="collection", value="CoralQA", quote="| System | CoralQA (top 200) |"),
        CellDraft(column="candidates", value="300", quote="All runs re-rank the top 200 candidates."),
        CellDraft(column="fine_tuning", value="fine-tuned", quote="not in the paper"),
        CellDraft(column="other", value="x", quote="x")], COLS, idx)
    assert [s.value for s in got] == ["CoralQA", "not stated", "not stated"]
    assert len(fails) == 3


def _row(paper: str, subject: str, value: str, settings: dict[str, str], quote: str = "q", **kw) -> Row:
    s = [Setting(dimension=k, value=v, quote=v if v != "not stated" else "", source="row") for k, v in settings.items()]
    r = Row(paper=paper, subject=subject, measure="M", raw=value, quote=quote, quote_ok=True,
            std=StdValue(value=value, unit="", decimals=len(value.split(".")[-1]) if "." in value else 0), **kw)
    cols = COLS + [Dimension(key=k, question="?", why="w") for k in settings if k not in {c.key for c in COLS}]
    r.setting_set = cells.cell_set(paper, s, cols)
    r.settings = r.setting_set.id
    return r


def test_one_rejected_cell_does_not_wipe_the_supported_ones() -> None:
    row = _row("P", "OrbitRank", "0.412", {"collection": "CoralQA", "candidates": "700", "fine_tuning": "fine-tuned"})
    replies = [{"verdicts": [{"id": "1", "supported": True}, {"id": "2", "supported": False},
                             {"id": "3", "supported": True}]}]
    trace: list[dict] = []
    cells.verify([row], COLS, PAPER, RecordedLM("fake", lambda _: json.dumps(replies.pop(0))), trace=trace)
    assert [s.value for s in row.setting_set.settings] == ["CoralQA", "not stated", "fine-tuned"]
    assert "verifier did not support" in row.setting_set.settings[1].note
    assert trace[0]["verdicts"] is not None


def test_an_unreadable_verifier_keeps_the_code_checked_cells() -> None:
    row = _row("P", "OrbitRank", "0.412", {"collection": "CoralQA", "candidates": "200", "fine_tuning": "not stated"})
    cells.verify([row], COLS, PAPER, RecordedLM("fake", lambda _: "not json"))
    assert [s.value for s in row.setting_set.settings] == ["CoralQA", "200", "not stated"]
    assert row.setting_set.settings[0].note.startswith("not verified")


def test_a_value_given_as_a_difference_is_worked_out() -> None:
    spec = Spec(qid="Q", question="?", type="best", subjects=[Name(label="OrbitRank"), Name(label="SeaT5")],
                measure=Name(label="MRR@10"))
    base = _row("P", "OrbitRank", "0.507", {"collection": "CoralQA", "candidates": "100", "fine_tuning": "not stated"})
    diff = _row("P", "SeaT5", "0.140", {"collection": "CoralQA", "candidates": "not stated",
                                        "fine_tuning": "not stated"}, relative_to="OrbitRank")
    other = _row("P2", "OrbitRank", "0.300", {"collection": "CoralQA", "candidates": "100",
                                              "fine_tuning": "not stated"})   # another paper: not the base
    cells.work_out([base, diff, other], spec, COLS, {id(diff): "-"})
    assert diff.std.value == "0.367" and "worked out" in diff.note
    assert {s.dimension: s.value for s in diff.setting_set.settings}["candidates"] == "100"   # base's cells taken
    lone = _row("P3", "SeaT5", "0.1", {"collection": "CoralQA"}, relative_to="OrbitRank")
    cells.work_out([lone], spec, COLS, {id(lone): "-"})
    assert lone.std is None and "no value of" in lone.note


# ---------------------------------------------------------------- links by code
def _spec(**kw) -> Spec:
    base = dict(qid="Q", question="Which has the highest MRR@10 on CoralQA when re-ranking the top 100?",
                type="best", subjects=[Name(label="OrbitRank"), Name(label="SeaT5")], measure=Name(label="MRR@10"),
                dimensions=[Dimension(key="collection", question="?", why="w", fixed_value="CoralQA",
                                      quote="on CoralQA"),
                            Dimension(key="candidates", question="?", why="w", type="number", fixed_value="100",
                                      quote="the top 100")])
    base.update(kw)
    return Spec(**base)


def test_links_decide_amounts_by_code() -> None:
    spec = _spec()
    q = links.question_set(spec)
    same = SettingSet(id="P/a", paper="P", settings=[Setting(dimension="collection", value="CoralQA", quote="CoralQA"),
                                                      Setting(dimension="candidates", value="depth 100", quote="d")])
    other = SettingSet(id="P/b", paper="P", settings=[Setting(dimension="collection", value="CoralQA", quote="C"),
                                                       Setting(dimension="candidates", value="1000", quote="d")])
    vague = SettingSet(id="P/c", paper="P", settings=[Setting(dimension="collection", value="CoralQA", quote="C")])
    dims = links.fixed_dims(spec)
    assert links.by_code(q, same, dims).verdict == "same"
    assert links.by_code(q, other, dims).verdict == "different"
    assert links.by_code(q, vague, dims).verdict == "unknown"


# ---------------------------------------------------------------- answers
def _links_same(spec: Spec, rows: list[Row]) -> list[Link]:
    return [Link(a=QUESTION, b=r.setting_set.id, verdict="same", by="code") for r in rows]


def test_best_ranks_subjects_and_names_the_missing_one() -> None:
    spec = _spec(subjects=[Name(label="OrbitRank"), Name(label="SeaT5"), Name(label="MinoDense")],
                 higher_is_better=True)
    rows = [_row("P", "OrbitRank", "0.507", {"collection": "CoralQA"}),
            _row("P", "SeaT5", "0.367", {"collection": "CoralQA", "candidates": "100"})]
    ans = answer.run(spec, rows, _links_same(spec, rows))
    g = ans.groups[0]
    assert g.winner == "OrbitRank" and g.missing == ["MinoDense"] and "not reported for MinoDense" in g.note


def test_effect_by_column_compares_one_subject_under_two_settings() -> None:
    spec = Spec(qid="Q", question="Does fine-tuning change MinoDense's recall on BeachNews?", type="effect",
                subjects=[Name(label="MinoDense")], measure=Name(label="recall"), by="fine_tuning",
                higher_is_better=True,
                dimensions=[Dimension(key="fine_tuning", question="?", why="w"),
                            Dimension(key="significance", question="?", why="w", kind="result")])
    a = _row("P", "MinoDense", "0.452", {"fine_tuning": "default", "significance": "not stated"}, quote="a",
             quote_start=10)
    b = _row("P", "MinoDense", "0.458", {"fine_tuning": "tuned", "significance": "not significant"}, quote="b",
             quote_start=20)
    ans = answer.run(spec, [a, b], [])
    e = ans.effects[0]
    assert e.basis == "by_column" and e.a == "MinoDense (tuned)" and e.b == "MinoDense (default)"
    assert e.difference == "0.006" and e.result == {"significance": "not significant"}
    assert "not significant" in ans.sentence


def test_list_without_a_subject_lists_the_subjects() -> None:
    spec = Spec(qid="Q", question="Which rankers were evaluated on CoralQA?", type="list", subjects=[],
                measure=Name(label="", known=False),
                dimensions=[Dimension(key="collection", question="?", why="w", fixed_value="CoralQA",
                                      quote="on CoralQA")])
    rows = [_row("P1", "OrbitRank", "0.4", {"collection": "CoralQA"}),
            _row("P2", "SeaT5", "0.3", {"collection": "CoralQA"}),
            _row("P2", "MinoDense", "0.2", {"collection": "BeachNews"})]
    lk = [Link(a=QUESTION, b=rows[0].setting_set.id, verdict="same", by="code"),
          Link(a=QUESTION, b=rows[1].setting_set.id, verdict="same", by="code"),
          Link(a=QUESTION, b=rows[2].setting_set.id, verdict="different", by="code")]
    ans = answer.run(spec, rows, lk)
    assert ans.items == ["OrbitRank", "SeaT5"]


def test_trend_orders_by_the_amount_column() -> None:
    spec = Spec(qid="Q", question="How does OrbitRank's nDCG@10 change as it is trained on more queries?",
                type="trend", subjects=[Name(label="OrbitRank")], measure=Name(label="nDCG@10"), by="queries",
                dimensions=[Dimension(key="queries", question="?", why="w", type="ordered")], columns=["queries"])
    rows = [_row("P", "OrbitRank", v, {"queries": q}, quote=q) for q, v in
            (("50,000", "0.647"), ("1000", "0.506"), ("5k", "0.527"))]
    ans = answer.run(spec, rows, [])
    s = ans.trend[0]
    assert [p["at"] for p in s.points] == ["1000", "5k", "50,000"] and s.direction == "increasing"


def test_a_difference_written_from_the_other_side_gives_the_other_subjects_value() -> None:
    spec = Spec(qid="Q", question="?", type="best", subjects=[Name(label="OrbitRank"), Name(label="SeaT5")],
                measure=Name(label="MRR@10"))
    base = _row("P", "OrbitRank", "0.507", {"collection": "CoralQA", "candidates": "100"})
    said = _row("P", "OrbitRank", "0.140", {"collection": "CoralQA", "candidates": "100"}, relative_to="SeaT5",
                quote="OrbitRank scores higher than SeaT5 by 0.140")
    cells.work_out([base, said], spec, COLS, {id(said): "+"})
    assert said.subject == "SeaT5" and said.std.value == "0.367" and said.relative_to == "OrbitRank"


def test_a_cell_value_may_be_re_punctuated_but_gets_no_new_words() -> None:
    idx = anchor.Index("In the RiverTask-2025 campaign, team Delta placed fifth. | Delta (group novice) | 3 |")
    got, _ = cells.check_cells([CellDraft(column="collection", value="RiverTask 2025",
                                          quote="In the RiverTask-2025 campaign")], COLS[:1], idx)
    assert got[0].value == "RiverTask 2025"
    got, _ = cells.check_cells([CellDraft(column="collection", value="novice participants",
                                          quote="| Delta (group novice) | 3 |")], COLS[:1], idx)
    assert got[0].value == "not stated"


def test_prune_drops_open_columns_that_tell_the_rows_nothing() -> None:
    from evqa.extract.paper_columns import prune
    dims = [Dimension(key="soil", question="?", why="w", fixed_value="clay", quote="on clay soil"),
            Dimension(key="season_note", question="?", why="w"),        # never stated: dropped
            Dimension(key="plot_size", question="?", why="w"),          # same value in every row: dropped
            Dimension(key="irrigation", question="?", why="w"),         # differs between rows: kept
            Dimension(key="seed_rate", question="?", why="w")]          # stated once, not stated once: kept
    spec = Spec(qid="x", question="?", type="lookup", subjects=[Name(label="Corvan")], measure=Name(label="yield"),
                dimensions=dims,
                columns=[d.key for d in dims[1:]])
    rows = [_row("P1", "Corvan", "4.1", {"soil": "clay", "season_note": "not stated", "plot_size": "10",
                                         "irrigation": "irrigated", "seed_rate": "200"}),
            _row("P2", "Corvan", "3.2", {"soil": "not stated", "season_note": "not stated", "plot_size": "10",
                                         "irrigation": "rain-fed", "seed_rate": "not stated"})]
    spec2, rows2, gone = prune(spec, rows)
    assert gone == ["season_note", "plot_size"] and spec2.columns == ["irrigation", "seed_rate"]
    assert [s.dimension for s in rows2[0].setting_set.settings] == ["soil", "irrigation", "seed_rate"]
    assert [s.dimension for s in rows[0].setting_set.settings][1] == "season_note"     # the input rows are untouched
    assert prune(spec, rows[:1])[2] == ["season_note"]                      # one row: a stated value is kept
