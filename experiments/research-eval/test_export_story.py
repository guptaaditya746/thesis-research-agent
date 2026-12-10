"""Checks on the story bundle. No model call: the export is run into a temp folder and its files are read back.

    cd backend && uv run python -m pytest ../experiments/research-eval/test_export_story.py -q
"""
from __future__ import annotations

import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("export_story", HERE / "export_story.py")
ex = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ex)          # importing must not run the export


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def bundle(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("story")
    ex.export(out)
    return out


@pytest.fixture(scope="module")
def index(bundle: Path) -> dict:
    return load(bundle / "index.json")


def test_every_fact_span_cuts_the_shown_text(bundle: Path, index: dict) -> None:
    facts = 0
    for row in index["papers"]:
        p = load(bundle / "papers" / f"{row['id']}.json")
        assert p["text"] == (ex.DATA / row["id"] / "paper.md").read_text(encoding="utf-8")
        for f in p["facts"]:
            assert f["printed"] == bool(f["spans"]), f["id"]
            for a, b in f["spans"]:
                assert ex.js_slice(p["text"], a, b) == f["shown"], f["id"]
        facts += len(p["facts"])
    assert facts == index["counts"]["facts"]["n"] > 0


def test_spans_are_javascript_offsets() -> None:
    text = "# T\n\n\U0001F600 scores 0.5 here"                 # one character outside the BMP before the number
    a = text.index("0.5")
    fact = {"id": "F1", "kind": "result", "about": "x", "measure": "m", "on": "", "setting": {}, "value": "0.5", "shown": "0.5",
            "unit": "", "printed": True, "where": {"slot": True}, "spans": [[a, a + 3]]}
    world = {"papers": {}, "tables": {}, "figures": {}}
    p = ex.paper_object("X1", text, [fact], world, None)
    assert p["facts"][0]["spans"] == [[a + 1, a + 4]] and p["grown"] is False and p["title"] == "T"
    assert ex.to_js({"evidence": [{"paper": "X1", "start": a, "end": a + 3}], "paper": ["X1"]}, {"X1": ex.js_offsets(text)}) == \
        {"evidence": [{"paper": "X1", "start": a + 1, "end": a + 4}], "paper": ["X1"]}
    with pytest.raises(ValueError, match="F1"):
        ex.paper_object("X1", text, [{**fact, "spans": [[a + 1, a + 4]]}], world, None)


def test_every_question_has_a_file_and_its_evidence_can_be_cut(bundle: Path, index: dict) -> None:
    assert index["sets"], "no set was exported"
    texts = {}
    for s in index["sets"]:
        lines = (ex.REPO / s["questions_file"]).read_text(encoding="utf-8").splitlines()
        qids = [json.loads(x)["qid"] for x in lines if x.strip()]
        assert qids == [q["qid"] for q in s["questions"]]
        for qid in qids:
            q = load(bundle / "questions" / s["name"] / f"{qid}.json")
            assert q["qid"] == qid and set(q["runs"]) == {r["run"] for r in s["runs"]}
            for pid in q["papers"]:
                texts.setdefault(pid, load(bundle / "papers" / f"{pid}.json")["text"])
            for f in q["gold"]["facts"].values():
                assert [ex.js_slice(texts[f["paper"]], a, b) for a, b in f["spans"]] == [f["shown"]] * len(f["spans"])
            for arms in q["runs"].values():
                for arm, e in arms.items():
                    for u in ((e["output"] or {}).get("result") or {}).get("used", []) if arm[0] in "NSF" else []:
                        if u.get("part") == "value":
                            text = texts.setdefault(u["paper"], load(bundle / "papers" / f"{u['paper']}.json")["text"])
                            assert ex.js_slice(text, u["start"], u["end"]).replace("−", "-") == u["shown"], (qid, arm, u["ref"])


def test_outcome_counts_match_the_question_rows(bundle: Path, index: dict) -> None:
    for s in index["sets"]:
        scores = load(bundle / "scores" / f"{s['name']}.json")
        assert list(scores["runs"]) == [r["run"] for r in s["runs"]]
        rows: dict = {}
        for q in s["questions"]:
            for run, arms in load(bundle / "questions" / s["name"] / f"{q['qid']}.json")["runs"].items():
                for arm, e in arms.items():
                    rows.setdefault((run, arm), Counter())[e["score"]["outcome"]] += 1
        for run, r in scores["runs"].items():
            for arm, a in r["arms"].items():
                assert a["outcomes"] == dict(rows[(run, arm)]), (s["name"], run, arm)
                assert sum(a["outcomes"].values()) == scores["questions"] == len(s["questions"])
                assert sum(n for t in a["by_type"].values() for n in t.values()) == scores["questions"]
        for arm, m in scores["summary"].items():
            per = [scores["runs"][r]["arms"][arm]["outcomes"] for r in m["runs"]]
            for o in scores["outcome_order"]:
                got = [p.get(o, 0) for p in per]
                assert (m["outcomes"][o]["min"], m["outcomes"][o]["max"]) == (min(got), max(got))
        for f in scores["funnel"]["runs"].values():
            counts = list(f["counts"].values())
            assert counts == sorted(counts, reverse=True) and counts[0] == len(f["facts"])
            assert f["questions"] + f["left_out"] == scores["questions"]


def test_caveat_references_resolve(bundle: Path, index: dict, tmp_path: Path, monkeypatch) -> None:
    assert [c["id"] for c in index["caveats"]] == [c["id"] for c in load(ex.CAVEATS)]
    for c in index["caveats"]:
        assert set(c["screens"]) <= set(range(1, 9)) and set(c["arms"]) <= set(index["arm_labels"])
        assert set(c["sets"]) <= {s["name"] for s in ex.SETS}
        assert all((bundle / "questions" / f"{q}.json").is_file() for q in c["qids"])
        assert all((bundle / "papers" / f"{p}.json").is_file() for p in c["papers"])
    base = {"id": "x", "text": "t", "status": "open", "screens": [1], "arms": [], "sets": [], "qids": [], "papers": []}
    for field, bad in (("arms", "Z"), ("sets", "nowhere"), ("qids", "dev2/zz99"), ("papers", "P999"), ("screens", 9)):
        (tmp_path / "caveats.json").write_text(json.dumps([{**base, field: [bad]}]), encoding="utf-8")
        monkeypatch.setattr(ex, "CAVEATS", tmp_path / "caveats.json")
        with pytest.raises(ValueError, match="does not exist"):
            ex.caveats(index["sets"], {p["id"] for p in index["papers"]})


def test_audit_says_what_was_run(bundle: Path) -> None:
    a = load(bundle / "audit.json")
    for r in a["reader_audit"]["readers"].values():
        for verdict in ("correct", "flagged", "silent"):
            assert all(isinstance(f[verdict], int) for f in r["features"])
    h = a["hidden_row"]
    assert h["status"] == ("run" if h["variants"] else "not run yet")
