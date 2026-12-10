"""Bind: say which labels of a source region meet which need of the Spec, by pointing at ids. Never copies a number.

Two independent readings of every region, then code:
- BindTable / BindText (generator): per need and option, the parts of the region that state it ("same") or state
  something else of the same kind ("different"), each with the part's own words; the name of the varying thing per
  row; whether the region is relevant at all.
- CheckParts (blind second reading): gets only pairs (requirement text, one part's raw text) and answers same,
  different or silent. It never sees the generator's verdicts, the question, the numbers' roles or the answer.
- Code (`records`): every filled cell or listed number becomes an evidence Record. Its value, unit and offsets come
  from source.py; its label texts stay raw. Per need the status is worked out from each reading on its own and the
  two are compared: equal -> that status; unequal -> "disputed". The generator's words must be inside the part they
  cite (a failed copy only drops the words: the verdict is a judgment about the raw part, which code holds anyway).

Status of one need for one table cell, from one reading: the row label and the column header are more exact than
the caption, so their verdicts win; among them "different" wins over "same"; with no verdict from either, the
caption's verdict; with none at all, "silent".

Contracts (docs/prompt-writing.md): one task per call, typed JSON, a quote where a judgment needs evidence, examples
from crops, schools and materials (normal, confusing, silent).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from evqa.compiler.calls import Meter
from evqa.compiler.source import Region, Table, Text, Value
from evqa.compiler.spec import Need, Spec

VERSION = "bind-table-v3 / bind-text-v2 / check-parts-v3 / referee-v1 (8 Dec 2026)"   # v1: runs/compiler/dev1, v2: dev2
SAME, DIFFERENT, SILENT, DISPUTED = "same", "different", "silent", "disputed"

TABLE_PROMPT = """Task: compare the labels of one table with a list of requirements. You point at labels by their id; you never copy a number. Reply with one JSON object and nothing else.

Inputs
- requirements: each with an id and a text. Ids starting with "q" are needs every counted number must meet. Ids starting with "o" are named alternatives.
- vary: the kind of thing that differs between the numbers to be compared ("" when nothing varies).
- table: the caption, the column headers (c1, c2, ...), the row labels (r1, r2, ...) with the header that stands above them, and the filled cells.

Output JSON
{"relevant": true | false,
 "judgments": [["q1", "caption", "same", "words"], ["q2", "r3", "different", "words"]],
 "names": [["r1", "name"]],
 "misread": ""}
A judgment is [requirement id, part, verdict, words]: part is "caption", a column id or a row id; verdict is "same" or "different".

Rules
- Go through every requirement and every part (the caption, each column header, each row label). The part says the requirement holds for its numbers: verdict "same". The part says something else of the same kind instead (another item, another measure, another value of that circumstance): verdict "different". The part says nothing about it: write no judgment for that pair.
- "different" needs another thing of the same kind: "sand" for the requirement "clay soil", "Mira" for "variety Kora". A part that names another kind of thing (a place when the requirement is an item, a measure when the requirement is a group) says nothing about the requirement: no judgment. The header above the row labels tells you what kind of thing the rows are; the column headers are usually another kind.
- words: the words of that part that tell you, copied exactly from the part. The wording may differ from the requirement ("heavy clay" and "clay content above 40%" can be the same; "term 3" and "third term" are the same; "experienced teachers" and "group experienced" are the same). Judge the meaning; copy the part's own words.
- A part that lists several alternatives and the required one is among them ("Yield on clay and sand" for the requirement "clay soil") is "same", never "different". The more exact header or label then separates them.
- names: only when vary is not empty. For each row label (or each column header, when the varying thing sits in the headers) give the words in it that name the varying thing, copied exactly ("Kora (irrigated)" with vary "variety" -> "Kora"; with vary "watering" -> "irrigated").
- relevant: false when no number of the table could be a value of the measure requirement (the caption and headers name only other measures, or the table holds no results); then judgments and names are []. When the requirements hold no measure, any table of reported results is relevant.
- misread: "" normally. When a requirement joins two different things in one text, so that no single label could ever be compared with it (a measure together with a place, for example), say which id and why in one short sentence.

Examples (other fields; the form matters, not the topic)
1) requirements [{"id":"q1","text":"grain yield"},{"id":"q2","text":"variety Kora"},{"id":"q3","text":"clay soil"}], vary ""
table: caption "Table 1. Grain yield (t/ha) by soil." | c1 "clay" | c2 "sand" | r1 "Kora" | r2 "Mira" | cells r1: c1=6.1, c2=4.9; r2: c1=5.5, c2=5.0
{"relevant":true,"judgments":[["q1","caption","same","Grain yield"],["q2","r1","same","Kora"],["q2","r2","different","Mira"],["q3","c1","same","clay"],["q3","c2","different","sand"]],"names":[],"misread":""}
2) requirements [{"id":"q1","text":"reading score"},{"id":"q2","text":"experienced teachers"},{"id":"o1","text":"term 1"},{"id":"o2","text":"term 3"}], vary "term"   (confusing: the group sits inside the row label, the terms in the headers, and two measures share the table)
table: caption "Table 4. Reading and maths scores." | c1 "reading, first term" | c2 "reading, third term" | c3 "maths, third term" | r1 "Class A (group experienced)" | r2 "Class A (group new)" | cells ...
{"relevant":true,"judgments":[["q1","caption","same","Reading"],["q1","c1","same","reading"],["q1","c2","same","reading"],["q1","c3","different","maths"],["q2","r1","same","group experienced"],["q2","r2","different","group new"],["o1","c1","same","first term"],["o1","c2","different","third term"],["o1","c3","different","third term"],["o2","c1","different","first term"],["o2","c2","same","third term"],["o2","c3","same","third term"]],"names":[["c1","first term"],["c2","third term"],["c3","third term"]],"misread":""}
3) requirements [{"id":"q1","text":"tensile strength"},{"id":"q2","text":"aged at 200 C"}], vary "alloy"   (silent: no part says anything about aging)
table: caption "Table 2. Tensile strength (MPa)." | c1 "strength" | r1 "Alloy A" | r2 "Alloy B" | cells r1: c1=298; r2: c1=312
{"relevant":true,"judgments":[["q1","caption","same","Tensile strength"]],"names":[["r1","Alloy A"],["r2","Alloy B"]],"misread":""}

requirements: {requirements}
vary: {vary}
table:
{table}
"""

TEXT_PROMPT = """Task: decide which numbers of one paragraph meet a list of requirements. You point at numbers by their id; you never retype a number. Reply with one JSON object and nothing else.

Inputs
- requirements: each with an id and a text. Ids starting with "q" are needs every counted number must meet. Ids starting with "o" are named alternatives.
- vary: the kind of thing that differs between the numbers to be compared ("" when nothing varies).
- paragraph: the text, with every number written as [[n3: 0.42]].

Output JSON
{"relevant": true | false,
 "values": [{"number": "n3", "kind": "value" | "gap",
             "judgments": [["q1", "same", "words"], ["q2", "different", "words"]],
             "name": "...", "than": "...", "sign": "above" | "below" | ""}],
 "misread": ""}
A judgment is [requirement id, verdict, words]; verdict is "same" or "different".

Rules
- List a number only when the paragraph reports it as a result or count for the measure requirement (kind "value"), or as the gap between two such results (kind "gap", as in "X is 0.14 above Y"). Leave out all other numbers: years, table numbers, sample sizes, thresholds, numbers of another measure.
- judgments, for a listed number: for every requirement the paragraph speaks to for this number, "same" when it says the requirement holds for this number, "different" when it says something else of the same kind holds instead. No judgment when the paragraph is silent about it for this number. words: copied exactly from the paragraph. The wording may differ from the requirement; judge the meaning.
- "different" needs another thing of the same kind as the requirement; words about another kind of thing say nothing about it.
- For a gap only: than = the paragraph's words naming the other result the gap is measured against, copied exactly; sign = "above" when this number's own result is the larger of the two, "below" when it is the smaller. For a value: than "" and sign "".
- name: only when vary is not empty: the paragraph's words naming the varying thing this number belongs to, copied exactly; "" when it does not say.
- relevant: false when the paragraph reports no such number; then values is [].
- misread: "" normally. When a requirement joins two different things in one text, say which id and why in one short sentence.

Examples (other fields)
1) requirements [{"id":"q1","text":"grain yield"},{"id":"q2","text":"variety Kora"},{"id":"q3","text":"clay soil"}], vary ""
paragraph: "In [[n1: 2019]] Kora yielded [[n2: 6.1]] t/ha on clay, while Mira reached [[n3: 5.5]] t/ha there."
{"relevant":true,"values":[{"number":"n2","kind":"value","judgments":[["q1","same","yielded"],["q2","same","Kora"],["q3","same","on clay"]],"name":"","than":"","sign":""},{"number":"n3","kind":"value","judgments":[["q1","same","reached"],["q2","different","Mira"],["q3","same","there"]],"name":"","than":"","sign":""}],"misread":""}
2) requirements [{"id":"q1","text":"tensile strength"},{"id":"o1","text":"Alloy A"},{"id":"o2","text":"Alloy B"}], vary "alloy"   (confusing: one number is a gap, not a result)
paragraph: "Alloy B reaches [[n1: 312]] MPa. Alloy A stays [[n2: 14]] MPa below Alloy B."
{"relevant":true,"values":[{"number":"n1","kind":"value","judgments":[["q1","same","MPa"],["o1","different","Alloy B"],["o2","same","Alloy B"]],"name":"Alloy B","than":"","sign":""},{"number":"n2","kind":"gap","judgments":[["q1","same","MPa below"],["o1","same","Alloy A"],["o2","different","Alloy A"]],"name":"Alloy A","than":"Alloy B","sign":"below"}],"misread":""}
3) requirements [{"id":"q1","text":"reading score"},{"id":"q2","text":"rural schools"}], vary ""   (no such number)
paragraph: "The survey covered [[n1: 48]] schools in [[n2: 2021]]."
{"relevant":false,"values":[],"misread":""}

requirements: {requirements}
vary: {vary}
paragraph:
{paragraph}
"""

CHECK_PROMPT = """Task: for each numbered pair, say what one part of a source states about a requirement. Reply with one JSON object and nothing else.

Inputs
- source: either a table without its numbers (the caption, the column headers c1, c2, ..., the row labels r1, r2, ...) or a passage in which every number is written as [[n3: 0.42]].
- pairs: each with a number "n", a "requirement" and a "part": for a table "caption", a column id or a row id; for a passage a number id.

Output JSON: {"verdicts": [[1, "same"], [2, "silent"], [3, "different"]]}   (one [n, verdict] for every pair)

Rules
- Table: judge what that one part says about the requirement. Use the rest of the table only to see what kind of thing the part names (an item, a measure, a place, a group): the header above the row labels says what kind the rows are, and the column headers are usually another kind. Passage: judge what the passage says about the requirement for that one number.
- same: the requirement holds. The wording may differ; the meaning counts ("third term" and "term 3"; "group experienced" and "experienced teachers").
- different: something else of the same kind is stated instead: another item, another measure, another value of that circumstance ("sand" for "clay soil"; "Mira" for "variety Kora").
- silent: nothing is said about this requirement. A part that names another kind of thing (a place when the requirement is an item; a measure when the requirement is a group) is silent, not different.
- A part that lists several alternatives with the required one among them is "same".

Examples (other fields)
source: caption "Table 1. Grain yield (t/ha) by soil." | c1 "clay" | c2 "sand" | rows (the header above the row labels is "Variety"): r1 "Kora (irrigated)" | r2 "Mira"
pairs: {"n":1,"requirement":"clay soil","part":"c2"} {"n":2,"requirement":"clay soil","part":"caption"} {"n":3,"requirement":"variety Kora","part":"c1"} {"n":4,"requirement":"variety Kora","part":"r2"} {"n":5,"requirement":"irrigated plots","part":"r1"} {"n":6,"requirement":"grain yield","part":"caption"} {"n":7,"requirement":"variety Kora","part":"caption"}
{"verdicts":[[1,"different"],[2,"silent"],[3,"silent"],[4,"different"],[5,"same"],[6,"same"],[7,"silent"]]}
(pairs 3 and 7: a soil or a caption about soils names no variety, so it is silent about "variety Kora", not different)
source: "Mira yielded [[n1: 5.5]] t/ha on clay in [[n2: 2019]]."
pairs: {"n":1,"requirement":"variety Kora","part":"n1"} {"n":2,"requirement":"sandy soil","part":"n1"} {"n":3,"requirement":"irrigated plots","part":"n1"}
{"verdicts":[[1,"different"],[2,"different"],[3,"silent"]]}

source:
{source}
pairs:
{pairs}
"""


REFEREE_PROMPT = """Task: for each numbered pair, decide carefully what one part of a source states about a requirement, and point at the words. Reply with one JSON object and nothing else.

Inputs
- source: either a table without its numbers (the caption, the column headers c1, c2, ..., the row labels r1, r2, ... with the header above them) or a passage in which every number is written as [[n3: 0.42]].
- pairs: each with a number "n", a "requirement" and a "part": for a table "caption", a column id or a row id; for a passage a number id.

Output JSON: {"verdicts": [[1, "same", "words"], [2, "silent", ""], [3, "different", "words"]]}   (one entry for every pair)

Rules
- same: the part (for a passage: the passage, about that number) says the requirement holds. The wording may differ; the meaning counts. A short form counts too: "(group experienced)" states "experienced teachers"; "(tilt 35)" states "panels tilted at 35 degrees"; "top 50" states "the 50 best".
- different: something else of the same kind is stated instead (another item, another measure, another value of that circumstance).
- silent: nothing is said about this requirement. A part that names another kind of thing is silent, not different. Read brackets and short notes inside the part before you say silent.
- words: for "same" and "different", the words of that part (or passage) that say so, copied exactly. A verdict you cannot support with copied words must be "silent" with words "".

Example (another field)
source: caption "Table 3. Tensile strength and hardness after aging (200 C)." | c1 "strength (MPa)" | c2 "hardness" | rows (the header above the row labels is "Alloy"): r1 "Alloy A" | r2 "Alloy B (as cast)"
pairs: {"n":1,"requirement":"aged at 200 C","part":"caption"} {"n":2,"requirement":"aged at 200 C","part":"r2"} {"n":3,"requirement":"tensile strength","part":"c2"} {"n":4,"requirement":"Alloy A","part":"c1"}
{"verdicts":[[1,"same","after aging (200 C)"],[2,"different","as cast"],[3,"different","hardness"],[4,"silent",""]]}

source:
{source}
pairs:
{pairs}
"""


@dataclass
class Record:
    """One reported number with its place, its raw labels and what was judged about it."""
    id: str                               # "<region>:<row>,<col>" or "<region>:<number id>"
    region: str
    paper: str
    kind: str                             # "cell" | "text" | "derived" (a result worked out from a stated gap)
    value: Value
    labels: dict[str, str]                # raw source labels: caption/column/row, or passage
    name: str = ""                        # the varying thing this number belongs to (raw words; "" = not named)
    gap: bool = False                     # a stated gap between two results, not a result itself
    than: str = ""                        # gap only: the source's words for the other result
    sign: str = ""                        # gap only: "above" | "below" (this record's own result against the other)
    basis: list[str] = field(default_factory=list)            # derived only: [gap record id, other record id]
    status: dict[str, str] = field(default_factory=dict)      # need/option id -> same | different | silent | disputed
    readings: dict[str, tuple[str, str]] = field(default_factory=dict)   # id -> (generator, checker)
    words: dict[str, str] = field(default_factory=dict)       # id -> the source words the generator pointed at

    def as_json(self) -> dict[str, Any]:
        v = self.value
        return {"id": self.id, "region": self.region, "paper": self.paper, "kind": self.kind,
                "raw": v.part.raw, "value": str(v.value), "shown": v.shown, "unit": v.unit, "spread": v.spread,
                "start": v.part.start, "end": v.part.end, "labels": self.labels, "name": self.name,
                "gap": self.gap, "than": self.than, "sign": self.sign, "basis": self.basis, "status": self.status,
                "readings": {k: list(x) for k, x in self.readings.items()}, "words": self.words}


@dataclass
class Bound:
    region: str
    relevant: bool
    records: list[Record] = field(default_factory=list)
    misread: str = ""
    problems: list[str] = field(default_factory=list)      # code notes: bad ids, words not in the part, ...
    raw: dict[str, Any] = field(default_factory=dict)       # the two replies, for the trace


def _squash(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("*", "")).strip().casefold()


def requirements_json(spec: Spec) -> str:
    return json.dumps([{"id": n.id, "text": n.text} for n in spec.items()], ensure_ascii=False)


def show_table(t: Table, cells: bool = True) -> str:
    lines = [f'caption: "{t.caption.raw if t.caption else ""}"', "columns:"]
    lines += [f'  {c}: "{t.header(c)}"' for c in t.columns]
    over = " / ".join(line[0].raw for line in t.head if line and line[0].raw)
    lines.append(f'rows (the header above the row labels is "{over}"):')
    lines += [f'  {r}: "{t.labels[r].raw}"' for r in t.rows]
    if not cells:
        return "\n".join(lines)
    lines.append("filled cells:")
    for r in t.rows:
        got = [f"{c}={t.cells[r, c].shown}" for c in t.columns if (r, c) in t.cells]
        got += [f'{c}="{t.unread[r, c].raw}"' for c in t.columns if (r, c) in t.unread]
        lines.append(f"  {r}: " + (", ".join(got) if got else "(none)"))
    return "\n".join(lines)


def show_text(x: Text) -> str:
    """The paragraph with every number marked as [[n1: 5]]."""
    out, at = [], x.start
    for nid, v in x.numbers.items():
        out.append(x.raw[at - x.start:v.part.start - x.start])
        out.append(f"[[{nid}: {v.part.raw}]]")
        at = v.part.end
    out.append(x.raw[at - x.start:])
    return "".join(out)


def _combine_cell(row: str | None, col: str | None, caption: str | None) -> str:
    exact = [v for v in (row, col) if v in (SAME, DIFFERENT)]
    if DIFFERENT in exact:
        return DIFFERENT
    if SAME in exact:
        return SAME
    return caption if caption in (SAME, DIFFERENT) else SILENT


def _agree(a: str, b: str) -> str:
    return a if a == b else DISPUTED


def _fields(j: Any, keys: tuple[str, ...]) -> list[str] | None:
    """One judgment as a list of strings, from the array form or (tolerated) the object form."""
    if isinstance(j, dict):
        j = [j.get(k) for k in keys]
    if not isinstance(j, list) or len(j) < len(keys) - 1:
        return None
    return [str(x) if x is not None else "" for x in [*j, ""][:len(keys)]]


def _verdicts(raw: dict[str, Any] | None, ids: set[str], parts: dict[str, str], problems: list[str],
              ) -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], str]]:
    """Generator judgments of a table reply as {(id, part): verdict}, and the copied words that are in the part."""
    got: dict[tuple[str, str], str] = {}
    words: dict[tuple[str, str], str] = {}
    for j in (raw or {}).get("judgments") or []:
        f = _fields(j, ("id", "part", "verdict", "words"))
        if f is None or f[0] not in ids or f[1] not in parts or f[2] not in (SAME, DIFFERENT):
            problems.append(f"judgment dropped (unknown id, part or verdict): {json.dumps(j, ensure_ascii=False)[:120]}")
            continue
        key = (f[0], f[1])
        if key in got and got[key] != f[2]:
            problems.append(f"two verdicts for {key}; kept as different")
            got[key] = DIFFERENT
        else:
            got[key] = f[2]
        if f[3] and _squash(f[3]) in _squash(parts[key[1]]):
            words[key] = f[3]
        elif f[3]:
            problems.append(f"{key[0]} at {key[1]}: words {f[3]!r} are not in the part")
    return got, words


def _check(source: str, pairs: list[dict[str, Any]], meter: Meter) -> dict[int, str]:
    """The blind second reading: {pair number: verdict}; a missing or odd verdict is left out (-> disputed)."""
    if not pairs:
        return {}
    out = meter.ask("check", CHECK_PROMPT.replace("{source}", source)
                    .replace("{pairs}", " ".join(json.dumps(p, ensure_ascii=False) for p in pairs)))
    got: dict[int, str] = {}
    for v in (out or {}).get("verdicts") or []:
        f = _fields(v, ("n", "verdict"))
        if f is not None and f[1] in (SAME, DIFFERENT, SILENT):
            try:
                got[int(f[0])] = f[1]
            except ValueError:
                continue
    return got


def _majority(a: str, b: str, c: str | None) -> str:
    """The verdict two of the three readings share; a pair read only twice and differently stays disputed.
    "silent" against "different" is settled as "silent": neither reading says the requirement holds, and silent
    is the weaker claim (the record stays a possible candidate instead of being ruled out)."""
    if a == b:
        return a
    if c is not None and c in (a, b):
        return c
    return SILENT if {a, b} == {SILENT, DIFFERENT} and c is None else DISPUTED


def _referee(source: str, texts: dict[str, str], want: list[tuple[str, str, str]], meter: Meter,
             ) -> dict[tuple[str, str], str]:
    """A third, careful reading of the pairs the first two readings disagree on: [(id, part, requirement text)].
    It must copy the words; a "same" or "different" whose words are not in the part counts as silent."""
    want = [w for w in want]
    if not want:
        return {}
    pairs = [{"n": i, "requirement": req, "part": part} for i, (_, part, req) in enumerate(want, 1)]
    out = meter.ask("referee", REFEREE_PROMPT.replace("{source}", source)
                    .replace("{pairs}", " ".join(json.dumps(p, ensure_ascii=False) for p in pairs)))
    got: dict[tuple[str, str], str] = {}
    for v in (out or {}).get("verdicts") or []:
        f = _fields(v, ("n", "verdict", "words"))
        if f is None or f[1] not in (SAME, DIFFERENT, SILENT) or not f[0].isdigit() or not 1 <= int(f[0]) <= len(want):
            continue
        nid, part, _ = want[int(f[0]) - 1]
        ok = f[1] == SILENT or (f[2] and _squash(f[2]) in _squash(texts[part]))
        got[(nid, part)] = f[1] if ok else SILENT
    return got


def bind_table(spec: Spec, t: Table, meter: Meter) -> Bound:
    prompt = TABLE_PROMPT.replace("{requirements}", requirements_json(spec)).replace("{vary}", spec.what) \
        .replace("{table}", show_table(t))
    raw = meter.ask("bind", prompt)
    out = Bound(t.id, bool((raw or {}).get("relevant")), misread=str((raw or {}).get("misread") or ""),
                raw={"bind": raw})
    if raw is None:
        out.problems.append("no readable bind reply")
        return out
    if not out.relevant or not t.cells:
        return out
    parts = {"caption": t.caption.raw if t.caption else ""}
    parts.update({c: t.header(c) for c in t.columns})
    parts.update({r: t.labels[r].raw for r in t.rows})
    ids = {n.id for n in spec.items()}
    gen, words = _verdicts(raw, ids, parts, out.problems)
    used_rows = sorted({r for r, _ in t.cells}, key=t.rows.index)
    used_cols = sorted({c for _, c in t.cells}, key=t.columns.index)
    check_parts = (["caption"] if parts["caption"] else []) + used_cols + used_rows
    pairs, where = [], {}
    for n in spec.items():
        for p in check_parts:
            pairs.append({"n": len(pairs) + 1, "requirement": n.text, "part": p})
            where[len(pairs)] = (n.id, p)
    second = {where[k]: v for k, v in _check(show_table(t, cells=False), pairs, meter).items() if k in where}
    out.raw["check"] = {"pairs": len(pairs), "verdicts": {f"{a}@{b}": v for (a, b), v in second.items()}}
    text_of = {n.id: n.text for n in spec.items()}
    clash = [(i, p, text_of[i]) for i in text_of for p in check_parts
             if gen.get((i, p), SILENT) != second.get((i, p)) and {gen.get((i, p), SILENT), second.get((i, p))}
             != {SILENT, DIFFERENT}]
    third = _referee(show_table(t, cells=False), parts, clash, meter)
    out.raw["referee"] = {"pairs": [f"{a}@{b}" for a, b, _ in clash], "verdicts": {f"{a}@{b}": v for (a, b), v in third.items()}}
    final = {(i, p): _majority(gen.get((i, p), SILENT), second.get((i, p), DISPUTED), third.get((i, p)))
             for i in text_of for p in check_parts}
    names: dict[str, str] = {}
    for x in raw.get("names") or []:
        f = _fields(x, ("part", "name"))
        if f is None or f[0] not in parts or not f[1]:
            continue
        if _squash(f[1]) in _squash(parts[f[0]]):
            names[f[0]] = f[1]
        else:
            out.problems.append(f"name {f[1]!r} is not in {f[0]}; the raw label is used")
    by_col = any(p.startswith("c") for p in names)
    for (r, c), value in t.cells.items():
        rec = Record(f"{t.id}:{r},{c}", t.id, t.paper, "cell", value,
                     {"caption": parts["caption"], "column": parts[c], "row": parts[r]})
        rec.name = names.get(c if by_col else r, "") or (parts[c] if by_col else parts[r])
        for n in spec.items():
            g = _combine_cell(gen.get((n.id, r)), gen.get((n.id, c)), gen.get((n.id, "caption")))
            checked = all((n.id, p) in second for p in (r, c)) and ((n.id, "caption") in second or not parts["caption"])
            s = _combine_cell(second.get((n.id, r)), second.get((n.id, c)), second.get((n.id, "caption"))) \
                if checked else DISPUTED
            rec.readings[n.id] = (g, s)
            f3 = [final.get((n.id, p), SILENT) for p in (r, c, "caption")]
            exact = f3[:2]
            if DIFFERENT in exact:
                rec.status[n.id] = DIFFERENT
            elif DISPUTED in exact:
                rec.status[n.id] = DISPUTED
            elif SAME in exact:
                rec.status[n.id] = SAME
            else:
                rec.status[n.id] = f3[2] if parts["caption"] else SILENT
            w = [words[k] for k in ((n.id, r), (n.id, c), (n.id, "caption")) if k in words]
            if w:
                rec.words[n.id] = " | ".join(w)
        out.records.append(rec)
    return out


def bind_text(spec: Spec, x: Text, meter: Meter) -> Bound:
    shown = show_text(x)
    prompt = TEXT_PROMPT.replace("{requirements}", requirements_json(spec)).replace("{vary}", spec.what) \
        .replace("{paragraph}", shown)
    raw = meter.ask("bind", prompt)
    out = Bound(x.id, bool((raw or {}).get("relevant")), misread=str((raw or {}).get("misread") or ""),
                raw={"bind": raw})
    if raw is None:
        out.problems.append("no readable bind reply")
        return out
    if not out.relevant:
        return out
    ids = {n.id for n in spec.items()}
    listed: dict[str, dict[str, Any]] = {}
    for v in raw.get("values") or []:
        if not isinstance(v, dict) or str(v.get("number")) not in x.numbers:
            out.problems.append(f"value dropped (unknown number id): {json.dumps(v, ensure_ascii=False)[:100]}")
            continue
        listed.setdefault(str(v["number"]), v)
    pairs, where = [], {}
    for nid in listed:
        for n in spec.items():
            pairs.append({"n": len(pairs) + 1, "requirement": n.text, "part": nid})
            where[len(pairs)] = (nid, n.id)
    second = {where[k]: v for k, v in _check(shown, pairs, meter).items() if k in where}
    out.raw["check"] = {"pairs": len(pairs), "verdicts": {f"{a}@{b}": v for (a, b), v in second.items()}}
    first: dict[tuple[str, str], str] = {}
    for nid, v in listed.items():
        for j in v.get("judgments") or []:
            f = _fields(j, ("id", "verdict", "words"))
            if f is not None and f[0] in ids and f[1] in (SAME, DIFFERENT):
                first[(nid, f[0])] = f[1]
    text_of = {n.id: n.text for n in spec.items()}
    clash = [(i, nid, text_of[i]) for nid in listed for i in text_of
             if first.get((nid, i), SILENT) != second.get((nid, i))
             and {first.get((nid, i), SILENT), second.get((nid, i))} != {SILENT, DIFFERENT}]
    third = _referee(shown, {nid: x.raw for nid in listed}, clash, meter)
    out.raw["referee"] = {"pairs": [f"{a}@{b}" for a, b, _ in clash], "verdicts": {f"{a}@{b}": v for (a, b), v in third.items()}}
    for nid, v in listed.items():
        rec = Record(f"{x.id}:{nid}", x.id, x.paper, "text", x.numbers[nid], {"passage": x.raw},
                     gap=v.get("kind") == "gap")
        for key in ("name", "than"):
            got = str(v.get(key) or "")
            setattr(rec, key, got if got and _squash(got) in _squash(x.raw) else "")
        rec.sign = v.get("sign") if v.get("sign") in ("above", "below") else ""
        gen = {}
        for j in v.get("judgments") or []:
            f = _fields(j, ("id", "verdict", "words"))
            if f is None or f[0] not in ids or f[1] not in (SAME, DIFFERENT):
                continue
            gen[f[0]] = f[1]
            if f[2] and _squash(f[2]) in _squash(x.raw):
                rec.words[f[0]] = f[2]
            elif f[2]:
                out.problems.append(f"{f[0]} at {nid}: words {f[2]!r} are not in the paragraph")
        for n in spec.items():
            g = gen.get(n.id, SILENT)
            s = second.get((nid, n.id), DISPUTED)
            rec.readings[n.id] = (g, s)
            rec.status[n.id] = _majority(g, s, third.get((n.id, nid)))
        out.records.append(rec)
    return out


def bind(spec: Spec, region: Region, meter: Meter) -> Bound:
    return bind_table(spec, region, meter) if isinstance(region, Table) else bind_text(spec, region, meter)
