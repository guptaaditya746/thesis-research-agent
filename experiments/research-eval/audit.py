"""Structural audit: does a reader represent each table cell of the grown corpus as the generator built it?

    cd backend && uv run python ../experiments/research-eval/audit.py

Truth = data/seed/webis100/world.json (the grid every table was rendered from) + facts.jsonl (the place of every
number in paper.md). The papers are the original; the truth is not derived from any converted form of them.
Readers: `research` (evqa.research.structure) and `compiler` (evqa.compiler.source, the 8 Dec source grid).

Per printed table number (a fact with a table place), one of:
  correct      the reader has a cell at that place with the right value, header path, row label and row group, in
               the table with the right printed number, the right caption text and all the table's rows (a
               continued table must be one table)
  flagged      the reader does not vouch for it and says so (broken row, unread cell, table not read as a table)
  silent       the reader presents it as a normal cell but value, header, label or group is wrong
For rows the generator damaged on purpose, "flagged" is the right outcome and "correct" is impossible by design.
Writes runs/research/audit/audit.json and prints a table per layout feature.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from evqa.compiler import source as old
from evqa.research import structure as new

REPO = Path(__file__).resolve().parents[2]
SEED, DATA = REPO / "data/seed/webis100", REPO / "data/dataset/webis100"
OUT = REPO / "runs/research/audit"
MARKS = "‡†§*"


def clean(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s).replace("**", "").strip()


def features(t: dict) -> list[str]:
    f = [f"layout:{t['layout']}"]
    if max(len(c) for c in t["cols"]) == 2:
        f.append("two-level header")
    if t["grouping"]:
        f.append(f"row groups ({t['grouping']})")
    if t["cont"]:
        f.append("continued")
    if t["notes"]:
        f.append("footnote marks")
    if t["label_col"]:
        f.append("label not in first column")
    cells = [c["text"] for r in t["rows"] for c in r["cells"] if c and c["fact"]]
    if any("±" in c for c in cells):
        f.append("mean ± spread")
    if any("[" in c for c in cells):
        f.append("interval")
    if any("," in c for c in cells):
        f.append("thousands separators")
    if any("(" in " ".join(c) for c in t["cols"]):
        f.append("unit in header")
    if any(c.rstrip("*").endswith((" ms", " GB")) for c in cells):
        f.append("unit in cell")
    if t["damage"]:
        f.append(f"damaged:{t['damage']['kind']}")
    return f


def judge_new(doc: new.Doc, t: dict, f: dict) -> tuple[str, str]:
    a, b = f["spans"][0]
    tab = next((x for x in doc.tables() if any(s <= a < e for s, e in x.spans)), None)
    if tab is None:
        return "flagged", "not read as a table"
    for r in tab.rows:
        for ci, c in enumerate(r.cells):
            if c.start <= a and b <= c.end:
                if not tab.number:
                    return "flagged", "table without a caption (a continuation block left on its own)"
                if tab.number != str(t["n"]):
                    return "silent", f"table number {tab.number} != {t['n']}"
                if tab.caption.strip() != t["caption"].strip():
                    return "silent", "caption is not the table's caption"
                if len(tab.rows) != len(t["rows"]):
                    return "silent", "the table object does not hold all rows of the table (a continued table left in two)"
                if r.broken or c.unread:
                    return "flagged", "broken row" if r.broken else "unread cell"
                if c.value is None or (c.value.start, c.value.end) != (a, b) or str(c.value.value) != str(float(f["value"]) if False else c.value.value):
                    return "silent", "number not found at its place"
                if float(c.value.value) != float(f["value"]):
                    return "silent", "wrong value"
                row = t["rows"][f["where"]["row"]]
                want_head = [x for x in t["cols"][f["where"]["col"]]]
                if tab.header[ci] != want_head:
                    return "silent", f"header {tab.header[ci]} != {want_head}"
                label = clean(row["cells"][t["label_col"]]["text"]).rstrip(MARKS)
                got = r.cells[t["label_col"] + (1 if "row-spans" in tab.flags and t["grouping"] == "span" else 0)].text if True else ""
                if t["grouping"] == "span":
                    texts = [x.text for x in r.cells]
                    if label not in texts or row["group"] not in texts:
                        return "silent", "label or spanning group missing"
                else:
                    if got != label:
                        return "silent", f"label {got!r} != {label!r}"
                    if (row["group"] if t["grouping"] else "") != r.group:
                        return "silent", f"group {r.group!r} != {row['group']!r}"
                marks = [m for m in row["marks"]]
                if sorted(marks) != sorted(r.cells[t["label_col"]].marks):
                    return "silent", "row marks differ"
                if marks and not all(any(n.mark == m for n in tab.notes) for m in marks):
                    return "silent", "mark without its note"
                return "correct", ""
    return "silent", "no cell at the number's place"


def judge_old(doc: old.Doc, t: dict, f: dict) -> tuple[str, str]:
    a, b = f["spans"][0]
    tab = next((x for x in doc.tables() if x.start <= a < x.end), None)
    if tab is None:
        return "flagged", "not read as a table (numbers stay in a text region)"
    for (rid, cid), v in tab.cells.items():
        if v.part.start <= a and b <= v.part.end:
            if not tab.regular:
                return "flagged", "table marked irregular"
            if float(v.value) != float(f["value"]):
                return "silent", "wrong value"
            want = " / ".join(t["cols"][f["where"]["col"]])
            if tab.header(cid) != want:
                return "silent", f"header {tab.header(cid)!r} != {want!r}"
            row = t["rows"][f["where"]["row"]]
            if clean(tab.labels[rid].raw) != clean(row["cells"][t["label_col"]]["text"]):
                return "silent", "row label is another column"
            if t["grouping"] and row["group"]:
                return "silent", "row group lost"
            return "correct", ""
    for (rid, cid), p in tab.unread.items():
        if p.start <= a and b <= p.end:
            return "flagged", "cell kept raw (not one number)"
    return ("flagged", "table marked irregular") if not tab.regular else ("silent", "number not in any cell")


def main() -> None:
    world = json.loads((SEED / "world.json").read_text())
    facts = [json.loads(x) for x in (SEED / "facts.jsonl").read_text().splitlines()]
    texts = {p: (DATA / p / "paper.md").read_text() for p in world["papers"]}
    readers = {"research": ({p: new.read_paper(p, x) for p, x in texts.items()}, judge_new),
               "compiler": ({p: old.read_paper(p, x) for p, x in texts.items()}, judge_old)}
    out: dict = {"tables": len(world["tables"]), "readers": {}}
    for name, (docs, judge) in readers.items():
        by_feature: dict[str, Counter] = defaultdict(Counter)
        total, tables, reasons = Counter(), defaultdict(Counter), Counter()
        dmg = Counter()
        for f in facts:
            if "table" not in f["where"] or not f["printed"]:
                continue
            t = world["tables"][f["where"]["table"]]
            verdict, why = judge(docs[f["paper"]], t, f)
            damaged = bool(f["where"].get("damaged"))
            (dmg if damaged else total)[verdict] += 1
            tables[t["id"]][verdict] += 1
            if verdict != "correct":
                reasons[f"{verdict}: {why.split(' [')[0][:60]}"] += 1
            for feat in features(t):
                if not feat.startswith("damaged") or damaged:
                    by_feature[feat][verdict] += 1
        per_table = Counter("silent" if c["silent"] else "flagged" if c["flagged"] else "correct" for c in tables.values())
        out["readers"][name] = {"cells": dict(total), "cells_in_damaged_rows": dict(dmg), "tables": dict(per_table),
                                "by_feature": {k: dict(v) for k, v in sorted(by_feature.items())},
                                "reasons": dict(reasons.most_common(12))}
        print(f"\n== {name}: cells {dict(total)} | damaged-row cells {dict(dmg)} | tables {dict(per_table)}")
        for k, v in sorted(by_feature.items()):
            print(f"   {k:32s} correct {v['correct']:5d}  flagged {v['flagged']:5d}  silent {v['silent']:5d}")
        for k, v in reasons.most_common(8):
            print(f"   why  {v:5d}  {k}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "audit.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
