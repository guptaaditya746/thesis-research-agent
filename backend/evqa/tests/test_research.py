"""Code-only tests of the research agent's parts (no model): structure, search, execution checks, the loop."""
from __future__ import annotations

import json

from evqa.compiler.calls import Meter
from evqa.research import execute as X
from evqa.research.agent import Limits, investigate
from evqa.research.index import Index
from evqa.research.structure import Table, check, read_paper
from evqa.research.tools import Toolkit

PAPER = """# Barley on Sandy Soil

A. Writer · Field Notes 2020

## 1 Setup

Plots were rain-fed unless marked otherwise. Each plot was sown 3 times. Borg (BG) is a short-straw variety.

## 2 Results

**Table 1.** Yield by variety.

| Variety | Yield (t/ha) | Straw (cm) |
|:---|---:|---:|
| Alva | 6.1 | 80 |
| BG‡ | **7.4** | 71 |
| Cila | 6.8 ± 0.3 | – |
| Dune | 5.2 [4.9, 5.5] | 66 |

‡ irrigated plot

<table>
<thead>
<tr><th rowspan="2">Variety</th><th colspan="2">North</th><th colspan="2">South</th></tr>
<tr><th>Yield@1</th><th>Yield@2</th><th>Yield@1</th><th>Yield@2</th></tr>
</thead>
<tbody>
<tr><td colspan="5"><i>Old lines</i></td></tr>
<tr><td>Alva</td><td>5.0</td><td>5.5</td><td>6.0</td><td>6.5</td></tr>
<tr><td>Borg<sup>‡</sup></td><td><b>7.0</b></td><td>7.5</td><td>8.0</td><td>8.5</td></tr>
<tr><td colspan="5"><i>New lines</i></td></tr>
<tr><td>Cila</td><td>6.0</td><td></td><td>6.2 7.1</td><td>6.4</td></tr>
</tbody>
</table>

**Table 2.** Yield in two regions and two years.

The best plot of the north reached 7.0 t/ha in the first year, as Table 2 shows.

| | East | | West | |
|:---|---:|---:|---:|---:|
| Variety | Yield | Straw | Yield | Straw |
| Alva | 1.1 | 10 | 2.1 | 20 |
| Cila | 1.2 | 11 | 2.2 | 21 |

**Table 3.** A table whose second header level stands in the first body line.

**Table 4.** Counts.

| Site | Plots | Seeds |
|:---|---:|---:|
| A | 12 | 8,841 |

**Table 4 (continued).**

| Site | Plots | Seeds |
|:---|---:|---:|
| B | 15 | 9,120 |

<table>
<thead>
<tr><th>Site</th><th>Plots</th></tr>
</thead>
<tbody>
<tr><td>A</td><td>3</td></tr>
</tbody>
</table>

**Table 5.** Late plots.

<table>
<thead>
<tr><th>Site</th><th>Plots</th></tr>
</thead>
<tbody>
<tr><td>B</td><td>4</td></tr>
</tbody>
</table>

**Table 5 (continued).**

![Figure 1](figures/f1.png)

**Figure 1.** Yield over the season.
"""


def kit() -> Toolkit:
    k = Toolkit({"P1": read_paper("P1", PAPER)})
    for t in ("P1/T1", "P1/T2", "P1/T3", "P1/T4"):
        k.read(t)
    return k


def test_every_part_points_at_its_own_text() -> None:
    doc = read_paper("P1", PAPER)
    assert check(doc) == []
    assert doc.title == "Barley on Sandy Soil" and doc.sections == ["P1/s1", "P1/s2"]


def test_pipe_table_cells_marks_notes() -> None:
    t = read_paper("P1", PAPER).objects["P1/T1"]
    assert isinstance(t, Table) and t.caption == "Yield by variety." and t.header == [["Variety"], ["Yield (t/ha)"], ["Straw (cm)"]]
    r2 = t.rows[1]
    assert r2.cells[0].text == "BG" and r2.cells[0].marks == ["‡"] and r2.cells[1].bold and str(r2.cells[1].value.value) == "7.4"
    assert t.notes[0].mark == "‡" and t.notes[0].text == "irrigated plot"
    assert str(t.rows[2].cells[1].value.spread) == "0.3" and t.rows[2].cells[2].blank
    assert (str(t.rows[3].cells[1].value.low), str(t.rows[3].cells[1].value.high)) == ("4.9", "5.5")


def test_html_table_header_levels_groups_and_a_caption_below() -> None:
    t = read_paper("P1", PAPER).objects["P1/T2"]
    assert t.header[1] == ["North", "Yield@1"] and t.header[4] == ["South", "Yield@2"] and "caption-below" in t.flags
    assert [r.group for r in t.rows] == ["Old lines", "Old lines", "New lines"]
    assert t.rows[1].cells[0].text == "Borg" and t.rows[1].cells[0].marks == ["‡"]
    cila = t.rows[2]
    assert cila.cells[2].blank and cila.cells[3].unread and "unread-cells" in t.flags       # "6.2 7.1" is not guessed


def test_second_header_level_in_the_first_body_line_is_filled_and_flagged() -> None:
    t = read_paper("P1", PAPER).objects["P1/T3"]
    assert "header-filled" in t.flags
    assert t.header == [["Variety"], ["East", "Yield"], ["East", "Straw"], ["West", "Yield"], ["West", "Straw"]]
    assert len(t.rows) == 2 and str(t.rows[0].cells[3].value.value) == "2.1"


def _one_table(table: str) -> Table:
    t = read_paper("P1", "# T\n\nA · B 2020\n\n## 1 Results\n\n**Table 1.** Scores.\n\n" + table + "\n").objects["P1/T1"]
    assert isinstance(t, Table)
    return t


def test_a_second_header_level_of_numbers_is_a_header_not_a_row() -> None:
    """Cut-offs under a spanning name ("nDCG@k" over "10 | 100 | 1000") are header names, never a data row."""
    want = [["System"], ["nDCG@k", "10"], ["nDCG@k", "100"], ["nDCG@k", "1000"]]
    pipe = "| System | nDCG@k | | |\n|:---|---:|---:|---:|\n| | 10 | 100 | 1000 |\n| Orvel | 0.31 | 0.45 | 0.52 |"
    above = "| System | nDCG@k | | |\n| | 10 | 100 | 1000 |\n|:---|---:|---:|---:|\n| Orvel | 0.31 | 0.45 | 0.52 |"
    row = "<tr><td>Orvel</td><td>0.31</td><td>0.45</td><td>0.52</td></tr>"
    top = '<tr><th>System</th><th colspan="3">nDCG@k</th></tr>'
    html_tbody = f"<table>\n<thead>\n{top}\n</thead>\n<tbody>\n<tr><td></td><td>10</td><td>100</td><td>1000</td></tr>\n{row}\n</tbody>\n</table>"
    html_td = f"<table>\n{top}\n<tr><td></td><td>10</td><td>100</td><td>1000</td></tr>\n{row}\n</table>"
    html_th = f"<table>\n{top}\n<tr><th></th><th>10</th><th>100</th><th>1000</th></tr>\n{row}\n</table>"
    for table in (pipe, above, html_tbody, html_td, html_th):
        t = _one_table(table)
        assert t.header == want, table
        assert [[c.text for c in r.cells] for r in t.rows] == [["Orvel", "0.31", "0.45", "0.52"]], table
    two = _one_table("| System | nDCG@k | | MRR@k | |\n|:---|---:|---:|---:|---:|\n| | 10 | 100 | 10 | 100 |\n| Orvel | 0.3 | 0.4 | 0.5 | 0.6 |")
    assert two.header[3:] == [["MRR@k", "10"], ["MRR@k", "100"]] and len(two.rows) == 1
    trend = _one_table("| Queries | nDCG@10 | |\n|:---|---:|---:|\n| 1000 | 0.31 | 0.2 |\n| 2000 | 0.35 | 0.3 |")
    assert len(trend.rows) == 2 and trend.rows[0].cells[0].text == "1000"     # a full line of numbers stays a row


def test_a_group_line_that_starts_with_a_digit_names_the_group() -> None:
    """Group lines such as "2-stage pipelines" or a year alone ("2021") name the rows below; they are not data rows."""
    pipe = _one_table("| System | nDCG@10 | MRR@10 |\n|:---|---:|---:|\n| 2-stage pipelines | | |\n| Orvel | 0.31 | 0.45 |\n"
                      "| **2021** | | |\n| Pim | 0.33 | 0.47 |\n| 1st-stage only | | |\n| Quon | 0.2 | 0.3 |")
    html = _one_table("<table>\n<thead>\n<tr><th>System</th><th>nDCG@10</th><th>MRR@10</th></tr>\n</thead>\n<tbody>\n"
                      '<tr><td colspan="3"><i>2-stage pipelines</i></td></tr>\n<tr><td>Orvel</td><td>0.31</td><td>0.45</td></tr>\n'
                      '<tr><td colspan="3">2021</td></tr>\n<tr><td>Pim</td><td>0.33</td><td>0.47</td></tr>\n'
                      "<tr><td>1st-stage only</td><td></td><td></td></tr>\n<tr><td>Quon</td><td>0.2</td><td>0.3</td></tr>\n"
                      "</tbody>\n</table>")
    for t in (pipe, html):
        assert [(r.group, r.cells[0].text) for r in t.rows] == [
            ("2-stage pipelines", "Orvel"), ("2021", "Pim"), ("1st-stage only", "Quon")], t.form
        assert "group-lines" in t.flags and not any(r.broken for r in t.rows)


def test_continued_table_is_one_table_and_thousands_are_numbers() -> None:
    t = read_paper("P1", PAPER).objects["P1/T4"]
    assert "continued" in t.flags and [r.cells[0].text for r in t.rows] == ["A", "B"]
    assert str(t.rows[1].cells[2].value.value) == "9120" and t.rows[1].cells[2].id == "P1/T4/r2c3"
    doc = read_paper("P1", PAPER)                       # the same with captions under the blocks
    t5 = doc.objects["P1/T5"]
    assert [r.cells[0].text for r in t5.rows] == ["A", "B"] and "continued" in t5.flags and len(doc.tables()) == 5


def test_a_sentence_that_starts_with_table_n_is_not_a_caption() -> None:
    text = ("# T\n\nA · B 2020\n\n## 1 Results\n\nTable 1 reports the scores of every system on both sets.\n\n"
            "| System | Score |\n|:---|---:|\n| Orvel | 0.4 |\n| Pim | 0.5 |\n\n**Table 1.** Scores of all systems.\n\n"
            "| System | Score |\n|:---|---:|\n| Quon | 0.6 |\n\n**Table 1 (continued).**\n\nMore text.\n")
    doc = read_paper("P1", text)
    t = doc.objects["P1/T1"]
    assert t.caption == "Scores of all systems." and [r.cells[0].text for r in t.rows] == ["Orvel", "Pim", "Quon"]
    assert len(doc.tables()) == 1 and "continued" in t.flags
    assert doc.objects["P1/p1"].text.startswith("Table 1 reports") and doc.objects["P1/p1"].refs == ["P1/T1"]


def test_a_row_with_the_wrong_cell_count_is_broken_not_shifted() -> None:
    bad = PAPER.replace("| Alva | 6.1 | 80 |", "| Alva | | 6.1 | 80 |")
    t = read_paper("P1", bad).objects["P1/T1"]
    assert t.rows[0].broken and "broken-rows" in t.flags
    k = Toolkit({"P1": read_paper("P1", bad)})
    assert "BROKEN" in k.read("P1/T1")
    assert isinstance(X.resolve(k, "P1/T1/r1c2"), str)                      # a broken row cannot be pointed at


def test_search_find_and_title() -> None:
    k = kit()
    ix = k.index
    assert ix.search("irrigated plot yield")[0].id == "P1/T1"
    assert ix.find("rain-fed") == {"P1": ["P1/p1"]}
    assert ix.titled("What does \"Barley on Sandy Soil\" say?") == ["P1"]
    assert k.holders(["Alva", "Straw"]) == ["P1/T1", "P1/T3"]


def test_extreme_needs_the_whole_column_and_keeps_set_aside_rows() -> None:
    k = kit()
    q = "Which variety has the highest yield without irrigation in \"Barley on Sandy Soil\"?"
    sub = X.compute(k, {"op": "extreme", "direction": "max", "scope": {"papers": ["P1"]},
                        "select": [{"table": "P1/T1", "column": "c2", "rows": ["r1", "r3"]}]}, q)
    assert sub["status"] == "failed" and any("whole column" in p for p in sub["problems"])
    out = X.compute(k, {"op": "extreme", "direction": "max", "scope": {"papers": ["P1"]},
                        "select": [{"table": "P1/T1", "column": "c2", "rows": "all", "except": {"r2": "note ‡: irrigated plot"}}]}, q)
    assert out["status"] == "ok" and out["names"] == ["Cila"] and out["values"] == ["6.8"] and out["candidates"] == 3
    assert out["set_aside"][0]["why"].startswith("note")


def test_an_unknown_row_qualifies_only_when_it_could_win() -> None:
    k = kit()
    q = "Which variety has the highest yield in \"Barley on Sandy Soil\"?"
    sel = {"table": "P1/T1", "column": "c2", "rows": "all"}
    low = X.compute(k, {"op": "extreme", "direction": "max", "scope": {"papers": ["P1"]},
                        "select": [{**sel, "unknown": {"r4": "nothing says how this plot was watered"}}]}, q)
    assert low["status"] == "ok" and low["unresolved"][0]["proof"]            # 5.2 cannot beat 7.4: proven irrelevant
    high = X.compute(k, {"op": "extreme", "direction": "max", "scope": {"papers": ["P1"]},
                         "select": [{**sel, "unknown": {"r2": "nothing says how this plot was watered"}}]}, q)
    assert high["status"] == "qualified" and high["names"] == ["Cila"] and high["could_change"][0]["row"] == "P1/T1/r2"


def test_scope_table_number_and_comparable_checks() -> None:
    k = kit()
    out = X.compute(k, {"op": "value", "refs": ["P1/T1/r1c2"], "scope": {"tables": ["P1/T1"]}}, "According to Table 3, what is Alva's yield?")
    assert out["status"] == "failed" and any("Table 3" in p for p in out["problems"])
    mixed = X.compute(k, {"op": "difference", "refs": ["P1/T2/r1c2", "P1/T2/r1c3"], "scope": "all"}, "difference?")
    assert mixed["status"] == "failed" and any("comparable" in p for p in mixed["problems"])           # @1 against @2
    units = X.compute(k, {"op": "difference", "refs": ["P1/T1/r1c2", "P1/T1/r1c3"], "scope": "all"}, "difference?")
    assert units["status"] == "failed"                                                                   # (t/ha) against (cm)
    ok = X.compute(k, {"op": "difference", "refs": ["P1/T1/r3c2", "P1/T1/r1c2"], "scope": "all"}, "difference?")
    assert ok["status"] == "ok" and ok["values"] == ["0.7"]
    assert X.compute(k, {"op": "value", "refs": ["P1/T1/r3c2:spread"], "scope": "all"}, "spread?")["values"] == ["0.3"]


def test_value_must_face_a_second_report_and_unread_evidence_is_refused() -> None:
    k = kit()
    one = X.compute(k, {"op": "value", "refs": ["P1/T2/r1c2"], "scope": "all"}, "Alva's Yield@1 in the north?")
    assert one["status"] == "ok"                                              # South > Yield@1 is another column, not a second report
    other = "# Another\n\nB · X 2021\n\n## 1 Results\n\n**Table 1.** Yields.\n\n| Variety | Yield |\n|:---|---:|\n| Alva | 9.9 |\n"
    k2 = Toolkit({"P1": read_paper("P1", PAPER), "P2": read_paper("P2", other)})
    k2.read("P2/T1")
    two = X.compute(k2, {"op": "value", "refs": ["P2/T1/r1c2"], "scope": "all"}, "Alva's yield?")
    assert two["status"] == "failed" and "P1/T3/r1c2" in two["problems"][0]           # same row label under East > Yield and West > Yield
    assert X.compute(k2, {"op": "value", "refs": ["P2/T1/r1c2"], "scope": {"papers": ["P2"]}}, "Alva's yield in Another?")["status"] == "ok"
    fresh = Toolkit({"P1": read_paper("P1", PAPER)})
    assert any("read these" in p for p in X.compute(fresh, {"op": "value", "refs": ["P1/T1/r1c2"], "scope": "all"}, "q")["problems"])


def test_named_candidates_must_stand_in_the_question_or_have_an_alias_quote() -> None:
    k = kit()
    k.read("P1/p1")
    spec = {"op": "extreme", "direction": "max", "scope": "all", "refs": ["P1/T1/r1c2", "P1/T1/r2c2"]}
    assert X.compute(k, spec, "Which of Alva and Borg has the higher yield?")["status"] == "failed"      # the table says BG
    alias = [{"name": "Borg", "label": "BG", "evidence": "P1/p1", "quote": "Borg (BG) is a short-straw variety"}]
    out = X.compute(k, {**spec, "alias": alias}, "Which of Alva and Borg has the higher yield?")
    assert out["status"] == "ok" and out["names"] == ["BG"]


def test_a_ranking_over_the_whole_corpus_may_not_leave_a_table_out() -> None:
    k = kit()
    q = "Which variety has the highest yield in any table?"
    sel = [{"table": "P1/T1", "column": "c2", "rows": "all"}]
    out = X.compute(k, {"op": "extreme", "direction": "max", "scope": "all", "select": sel}, q)
    assert out["status"] == "failed" and "P1/T3" in out["problems"][0] and "P1/T2" in out["problems"][0]
    done = X.compute(k, {"op": "extreme", "direction": "max", "scope": "all", "select": sel,
                         "considered": {"P1/T2": "yield per region and year, another measure", "P1/T3": "yields of other sites"}}, q)
    assert done["status"] == "ok" and {x["table"] for x in done["also_about_this"]} == {"P1/T2", "P1/T3"}
    named = "Which variety has the highest yield in \"Barley on Sandy Soil\"?"
    one = X.compute(k, {"op": "extreme", "direction": "max", "scope": {"papers": ["P1"]}, "select": sel}, named)
    assert one["status"] == "ok" and len(one["also_about_this"]) == 2                 # the paper is named: listed, not required


def test_list_gives_the_rows_that_have_a_value_and_long_brackets_are_not_units() -> None:
    k = kit()
    out = X.compute(k, {"op": "list", "scope": {"papers": ["P1"]}, "select": [{"table": "P1/T1", "column": "c3", "rows": "all"}]}, "For which varieties is straw reported in \"Barley on Sandy Soil\"?")
    assert out["names"] == ["Alva", "BG", "Dune"] and out["set_aside"][0]["why"].startswith("the paper leaves")
    doc = "# T\n\nA · B 2020\n\n## 1 R\n\n**Table 1.** Score.\n\n| System | Set (plain, small) | Set (plain, large) |\n|:---|---:|---:|\n| Orvel | 0.4 | 0.5 |\n"
    k2 = Toolkit({"P9": read_paper("P9", doc)})
    k2.read("P9/T1")
    spec = {"op": "difference", "refs": ["P9/T1/r1c3", "P9/T1/r1c2"], "scope": {"papers": ["P9"]}}
    assert any("different headers" in p for p in X.compute(k2, spec, "gain?")["problems"])        # the model must say why
    assert X.compute(k2, {**spec, "same_measure": "both columns are the score, on two sets"}, "gain?")["values"] == ["0.1"]


def test_filter_bound_must_stand_in_the_question() -> None:
    k = kit()
    sel = [{"table": "P1/T1", "column": "c2", "rows": "all"}]
    sc = {"papers": ["P1"]}
    bad = X.compute(k, {"op": "filter", "bound": {"op": ">=", "number": "6.5"}, "select": sel, "scope": sc}, "Which reach at least 6?")
    assert bad["status"] == "failed"
    out = X.compute(k, {"op": "filter", "bound": {"op": ">=", "number": "6.5"}, "select": sel, "scope": sc}, "Which reach at least 6.5 t/ha?")
    assert out["names"] == ["BG", "Cila"]


def test_absent_is_bounded_by_what_was_read() -> None:
    k = Toolkit({"P1": read_paper("P1", PAPER)})
    q = "What protein content does Alva have under Straw?"
    spec = {"reason": "not_reported", "terms": ["Alva", "Straw"], "inspected": []}
    first = X.absent(k, spec, q)
    assert first["status"] == "failed" and "P1/T1" in first["problems"][0]
    late = X.absent(k, spec, q, last=True)
    assert late["status"] == "none" and late["bounded"] is False and "NOT read" in late["sentence"]
    k.read("P1/T1")
    k.read("P1/T3")
    done = X.absent(k, spec, q)
    assert done["status"] == "none" and done["bounded"] is True
    assert X.absent(k, {**spec, "say": "it is 12.5"}, q)["status"] == "failed"            # no new number in the explanation
    assert X.absent(k, {**spec, "terms": ["Protein index"]}, q)["status"] == "failed"     # terms must come from the question


def test_points_need_exact_quotes_and_add_no_number() -> None:
    k = kit()
    k.read("P1/p1")
    good = {"points": [{"say": "Each plot was sown 3 times.", "evidence": "P1/p1", "quote": "Each plot was sown 3 times"}]}
    assert X.points(k, good, "q")["status"] == "ok"
    assert X.points(k, {"points": [{"say": "Sown 4 times.", "evidence": "P1/p1", "quote": "Each plot was sown 3 times"}]}, "q")["status"] == "failed"
    assert X.points(k, {"points": [{"say": "Sown often.", "evidence": "P1/p1", "quote": "plots were sown often"}]}, "q")["status"] == "failed"


def _scripted(replies: list[dict]):
    it = iter(replies)
    return lambda step, prompt: json.dumps(next(it))


def test_loop_a_failed_computation_cannot_become_the_answer() -> None:
    docs = {"P1": read_paper("P1", PAPER)}
    bad = {"tool": "compute", "op": "extreme", "direction": "max", "scope": {"papers": ["P1"]},
           "select": [{"table": "P1/T1", "column": "c2", "rows": ["r1"]}]}
    good = {"tool": "compute", "op": "extreme", "direction": "max", "scope": {"papers": ["P1"]},
            "select": [{"table": "P1/T1", "column": "c2", "rows": "all"}]}
    meter = Meter("t", ask=_scripted([{"note": "", "calls": [{"tool": "read", "id": "P1/T1"}, bad, {"tool": "answer", "use": "k1"}]},
                                      {"note": "", "calls": [good, {"tool": "answer", "use": "k2"}]}]))
    out = investigate("q", "Which variety has the highest yield in \"Barley on Sandy Soil\"?", docs, meter, index=Index(docs), limits=Limits(turns=3))
    assert out["turns"] == 2 and out["status"] == "answered" and out["names"] == ["BG"] and out["computes"]["k1"]["status"] == "failed"
    assert out["start_context"]["kept"]
    assert isinstance(out["start_context"]["previews"], str)
    assert out["evidence"][0]["paper"] == "P1" and PAPER[out["evidence"][0]["start"]:out["evidence"][0]["end"]] == "7.4"


def test_loop_stops_at_the_turn_limit_and_says_so() -> None:
    docs = {"P1": read_paper("P1", PAPER)}
    meter = Meter("t", ask=_scripted([{"note": "", "calls": [{"tool": "search", "query": "yield"}]}] * 2))
    out = investigate("q", "What is the yield of Zorn?", docs, meter, index=Index(docs), limits=Limits(turns=2))
    assert out["status"] == "exhausted" and out["values"] == [] and out["turns"] == 2


def test_reasons_must_be_phrases_and_broken_rows_cannot_be_set_aside() -> None:
    k = kit()
    q = "Which variety has the highest yield in \"Barley on Sandy Soil\"?"
    sel = {"table": "P1/T1", "column": "c2", "rows": "all"}
    lazy = X.compute(k, {"op": "extreme", "direction": "max", "scope": {"papers": ["P1"]}, "select": [{**sel, "except": {"r2": "x"}}]}, q)
    assert lazy["status"] == "failed" and "says nothing" in lazy["problems"][0]
    bad = PAPER.replace("| Alva | 6.1 | 80 |", "| Alva | | 6.1 | 80 |")
    kb = Toolkit({"P1": read_paper("P1", bad)})
    kb.read("P1/T1")
    hide = X.compute(kb, {"op": "extreme", "direction": "max", "scope": {"papers": ["P1"]},
                          "select": [{**sel, "except": {"r1": "the row is broken in the source"}}]}, q)
    assert hide["status"] == "failed" and "cannot be set aside by choice" in hide["problems"][0]
    keep = X.compute(kb, {"op": "extreme", "direction": "max", "scope": {"papers": ["P1"]}, "select": [sel]}, q)
    assert keep["status"] == "qualified" and keep["could_change"][0]["row"] == "P1/T1/r1"       # 80 could beat 7.4
    loose = X.compute(kb, {"op": "value", "refs": ["P1/T1/r1x3"], "scope": {"papers": ["P1"]}}, q)
    assert loose["status"] == "qualified" and loose["values"] == ["6.1"] and "BROKEN ROW" in loose["sentence"]


def test_named_candidates_are_whole_names_and_at_least_two() -> None:
    k = kit()
    one = X.compute(k, {"op": "extreme", "direction": "max", "scope": {"papers": ["P1"]}, "refs": ["P1/T1/r1c2"]},
                    "Is Alva the best in \"Barley on Sandy Soil\"?")
    assert one["status"] == "failed" and any("at least two" in p for p in one["problems"])
    part = X.compute(k, {"op": "extreme", "direction": "max", "scope": {"papers": ["P1"]}, "refs": ["P1/T1/r1c2", "P1/T1/r3c2"]},
                     "Which of Alvarez and Cila is higher in \"Barley on Sandy Soil\"?")
    assert part["status"] == "failed" and any("r1c2 is named" in p for p in part["problems"])        # Alva is not Alvarez
    assert X.named_in("runs a-dense-1b and x", "a-dense-1") is False and X.named_in("run a-dense-1, then", "a-dense-1")


def test_bound_is_a_number_of_the_question_not_a_part_of_one() -> None:
    k = kit()
    sel = [{"table": "P1/T1", "column": "c2", "rows": "all"}]
    out = X.compute(k, {"op": "filter", "bound": {"op": ">=", "number": "5"}, "select": sel, "scope": {"papers": ["P1"]}},
                    "Which reach at least 6.5 t/ha in \"Barley on Sandy Soil\"?")
    assert out["status"] == "failed" and any("numbers in the question" in p for p in out["problems"])


def test_absent_cannot_be_claimed_with_loose_terms_or_without_reading() -> None:
    k = Toolkit({"P1": read_paper("P1", PAPER)})
    q = "What protein content does Alva have under Straw?"
    assert X.absent(k, {"reason": "not_reported", "terms": [q]}, q)["status"] == "failed"                      # a sentence is not a name
    assert X.absent(k, {"reason": "not_reported", "terms": ["Alv"]}, q)["status"] == "failed"                  # a part of a name
    ghost = X.absent(k, {"reason": "not_reported", "terms": ["Alva", "protein"]}, q)
    assert ghost["status"] == "failed" and any("stand nowhere" in p for p in ghost["problems"])                # that is not_found
    assert X.absent(k, {"reason": "not_found", "terms": ["Alva", "protein"]}, q)["status"] == "none"
    assert X.absent(k, {"reason": "not_found", "terms": ["Alva", "Straw"]}, q)["status"] == "failed"           # both stand somewhere
    assert X.absent(k, {"reason": "not_reported", "terms": ["Alva"], "say": "see Table 1 and Figure 1"}, q)["problems"][0].startswith("the objects")


def test_points_need_a_read_paragraph_and_a_real_quote() -> None:
    k = kit()
    table = X.points(k, {"points": [{"say": "Alva has the highest yield.", "evidence": "P1/T1", "quote": "Alva"}]}, "q")
    assert table["status"] == "failed" and "paragraph" in table["problems"][0]
    k.read("P1/p1")
    short = X.points(k, {"points": [{"say": "Plots were rain-fed.", "evidence": "P1/p1", "quote": "rain-fed"}]}, "q")
    assert short["status"] == "failed" and "four words" in short["problems"][0]
    ok = X.points(k, {"points": [{"say": "Plots were rain-fed.", "evidence": "P1/p1", "quote": "Plots were rain-fed unless marked otherwise"}]}, "q")
    assert ok["status"] == "ok" and ok["quoted_not_computed"] and PAPER[ok["used"][0]["start"]:ok["used"][0]["end"]].startswith("Plots were rain-fed")


def test_a_cut_section_marks_only_what_it_showed_as_read() -> None:
    long = "# T\n\nA · B 2020\n\n## 1 Long\n\n" + "\n\n".join(f"Paragraph {i} " + "word " * 300 for i in range(1, 9)) + "\n"
    k = Toolkit({"P1": read_paper("P1", long)})
    out = k.read("P1/s1")
    assert "cut here" in out and "P1/p1" in k.seen and "P1/p8" not in k.seen and "P1/p8" in out


def test_loop_takes_a_bare_answer_and_refuses_an_empty_use() -> None:
    docs = {"P1": read_paper("P1", PAPER)}
    q = "Which variety has the highest yield in \"Barley on Sandy Soil\"?"
    bare = Meter("t", ask=_scripted([{"text": "BG has the highest yield.", "values": "7.4", "names": ["BG"], "evidence": ["P1/T1/r2c2"], "none": "false"}]))
    out = investigate("q", q, docs, bare, index=Index(docs), limits=Limits(turns=1), mode="free")
    assert out["status"] == "answered" and out["values"] == ["7.4"] and out["names"] == ["BG"] and out["evidence"][0]["ref"] == "P1/T1/r2c2"
    empty = Meter("t", ask=_scripted([{"note": "", "calls": [{"tool": "answer", "use": []}]},
                                      {"note": "", "calls": [{"tool": "compute", "op": "extreme", "direction": "max", "position": "first",
                                                              "scope": {"papers": ["P1"]}, "select": [{"table": "P1/T1", "column": "c2"}]},
                                                             {"tool": "outline", "paper": ["P1"]}]},
                                      {"note": "", "calls": [{"tool": "read", "id": "P1/T1"},
                                                             {"tool": "compute", "op": "extreme", "direction": "max", "scope": {"papers": ["P1"]},
                                                              "select": [{"table": "P1/T1", "column": "c2", "rows": "all"}]},
                                                             {"tool": "answer", "use": "last"}]}]))
    out = investigate("q", q, docs, empty, index=Index(docs), limits=Limits(turns=4))
    assert out["status"] == "answered" and out["names"] == ["BG"] and out["turns"] == 3 and out["computes"]["k1"]["status"] == "failed"


def test_trend_orders_by_the_step_column_and_names_the_direction() -> None:
    doc = ("# T\n\nA · B 2020\n\n## 1 R\n\n**Table 1.** Score by pool size.\n\n| Pool | Score | Cost |\n|:---|---:|---:|\n"
           "| 100 | 0.50 | 3 |\n| 10 | 0.40 | 1 |\n| 1,000 | 0.45 | 9 |\n| all | 0.44 | 20 |\n")
    k = Toolkit({"P9": read_paper("P9", doc)})
    k.read("P9/T1")
    q = "How does the score change with the pool size in \"T\"?"
    out = X.compute(k, {"op": "trend", "by": "c1", "select": [{"table": "P9/T1", "column": "c2", "rows": "all"}], "scope": {"papers": ["P9"]}}, q)
    assert out["status"] == "ok" and out["direction"] == "peak" and out["values"] == ["0.40", "0.50", "0.45"] and out["steps"] == ["10", "100", "1,000"]
    assert out["set_aside"][0]["why"].startswith("no number in the step column")
    cost = X.compute(k, {"op": "trend", "by": "c1", "select": [{"table": "P9/T1", "column": "c3", "rows": "all"}], "scope": {"papers": ["P9"]}}, q)
    assert cost["direction"] == "rising"
