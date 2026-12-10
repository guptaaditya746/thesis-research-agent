"""Compiler-lite: the same source grid, status rules and code execution, with ONE reading call for the question
and all its sources instead of one question call plus one bind call per region.

    out = answer_lite("q1", "Which ... ?", index, Meter("q1"))

Built on 8 Dec 2026 after the first fresh run, where the full loop (pipeline.py) cost about 11 model calls per
question against 2 for the minimal answerer and gave the same number of fully supported answers. What is kept:
values and places come from the grid, the model only points at labels, a blind second reading checks every label
judgment (one check call per relevant region, a referee call only for disagreements), and execute.py decides.
What is dropped: the separate question call, per-region bind calls, search rounds, the screen and the scope sweep.
The regions are the best tables and paragraphs for the question's own words (the minimal baseline's retrieval), so
an open candidate set is "qualified" and an absence is "not found in the sources read", never "not reported".
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from evqa.compiler import bind as B
from evqa.compiler import execute as X
from evqa.compiler import spec as SP
from evqa.compiler.calls import Meter
from evqa.compiler.locate import Index
from evqa.compiler.pipeline import _finish, _Run
from evqa.compiler.source import Table

VERSION = "compiler-lite-v1 (8 Dec 2026)"


def _between(text: str, start: str, end: str) -> str:
    return text[text.index(start) + len(start):text.index(end)].strip()


PROMPT = """Task: read one research question and its sources. Write down what a correct answer needs, then say which labels of each source meet those needs. You point at labels and numbers by their id; you never copy a number and you do not answer the question. Reply with one JSON object and nothing else.

Output JSON
{"reading": {"operation": ..., "needs": [...], "vary": ..., "direction": ..., "position": 1, "scope": "", "left_out": ""},
 "sources": [{"source": "<table id>", "relevant": true | false, "judgments": [["q1", "caption", "same", "words"]], "names": [["r1", "name"]]},
             {"source": "<paragraph id>", "relevant": true | false, "values": [{"number": "n3", "kind": "value" | "gap", "judgments": [["q1", "same", "words"]], "name": "", "than": "", "sign": ""}]}]}
Give one entry in "sources" for every source below.

PART 1: the reading (what a correct answer needs)
{reading_format}

{reading_rules}

PART 2a: every table (use the ids of the needs and options of your reading as requirement ids)
A judgment is [requirement id, part, verdict, words]: part is "caption", a column id or a row id; verdict is "same" or "different".
{table_rules}

PART 2b: every paragraph
A judgment is [requirement id, verdict, words]; verdict is "same" or "different".
{text_rules}

Example (another field; the form matters, not the topic)
question: "After aging at 200 C, which alloy has the higher tensile strength, Alloy A or Alloy B?"
sources:
[table M/T2]
caption: "Table 2. Tensile strength (MPa) after aging."
columns:
  c1: "aged 150 C"
  c2: "aged 200 C"
rows (the header above the row labels is "Alloy"):
  r1: "Alloy A"
  r2: "Alloy C"
filled cells:
  r1: c1=290, c2=298
  r2: c1=301, c2=305
[paragraph M/x9]
After aging at 200 C, Alloy B reaches [[n1: 312]] MPa, measured on [[n2: 5]] bars.
{"reading":{"operation":"extreme","needs":[{"id":"q1","role":"measure","text":"tensile strength","quote":"tensile strength"},{"id":"q2","role":"condition","text":"aged at 200 C","quote":"After aging at 200 C"}],"vary":{"what":"alloy","options":[{"id":"o1","text":"Alloy A","quote":"Alloy A"},{"id":"o2","text":"Alloy B","quote":"Alloy B"}]},"direction":"higher","position":1,"scope":"","left_out":""},"sources":[{"source":"M/T2","relevant":true,"judgments":[["q1","caption","same","Tensile strength"],["q2","c1","different","aged 150 C"],["q2","c2","same","aged 200 C"],["o1","r1","same","Alloy A"],["o1","r2","different","Alloy C"],["o2","r1","different","Alloy A"],["o2","r2","different","Alloy C"]],"names":[["r1","Alloy A"],["r2","Alloy C"]]},{"source":"M/x9","relevant":true,"values":[{"number":"n1","kind":"value","judgments":[["q1","same","MPa"],["q2","same","After aging at 200 C"],["o1","different","Alloy B"],["o2","same","Alloy B"]],"name":"Alloy B","than":"","sign":""}]}]}

question: {question}
sources:
{sources}
"""


def build_prompt(question: str, sources: str) -> str:
    return (PROMPT
            .replace("{reading_format}", _between(SP.PROMPT, "Output JSON\n", "Definitions"))
            .replace("{reading_rules}", _between(SP.PROMPT, "Definitions\n", "Examples (other fields"))
            .replace("{table_rules}", _between(B.TABLE_PROMPT, "Rules\n", "Examples (other fields"))
            .replace("{text_rules}", _between(B.TEXT_PROMPT, "Rules\n", "Examples (other fields"))
            .replace("{question}", question).replace("{sources}", sources))


class _Replay(Meter):
    """Gives bind.py the region's part of the one reading reply as its "bind" reply; check and referee calls go on
    to the real meter."""

    def __init__(self, real: Meter, reply: dict[str, Any]) -> None:
        super().__init__(real.label)
        self.real, self.reply = real, reply

    def ask(self, step: str, prompt: str) -> dict[str, Any] | None:
        return self.reply if step == "bind" else self.real.ask(step, prompt)


def answer_lite(qid: str, question: str, index: Index, meter: Meter, *, tables: int = 4, paragraphs: int = 6,
                given: list[str] | None = None, keep_rows: dict[str, set[str]] | None = None) -> dict[str, Any]:
    t0 = time.monotonic()
    run = _Run(index, meter, _limits(), keep_rows)
    out: dict[str, Any] = {"qid": qid, "question": question, "version": VERSION,
                           "prompts": [SP.VERSION, B.VERSION]}
    if given is None:
        ranked = index.rank(SP.Spec(question, "lookup", [SP.Need("q", "condition", question)]))
        rids = [r for r, _ in ranked if isinstance(index.regions[r], Table)][:tables]
        rids += [r for r, _ in ranked if not isinstance(index.regions[r], Table)][:paragraphs]
    else:
        rids = [r for r in given if r in index.regions]
    shown = []
    for rid in rids:
        r = run.region(rid)
        shown.append(f"[table {rid}]\n{B.show_table(r)}" if isinstance(r, Table) else f"[paragraph {rid}]\n{B.show_text(r)}")
    prompt = build_prompt(question, "\n".join(shown))
    raw = meter.ask("read", prompt)
    reading = (raw or {}).get("reading") if isinstance((raw or {}).get("reading"), dict) else None
    bad = ["the reply was not one JSON object with a reading"] if reading is None else SP.problems(reading, question)
    history: list[dict[str, Any]] = []
    if bad:
        history = [{"reading": reading, "replaced_because": bad}]
        fix = SP.REPAIR.replace("{problems}", "\n".join(f"- {b}" for b in bad)) \
            .replace("{reply}", json.dumps(raw, ensure_ascii=False))
        raw = meter.ask("read_repair", fix + prompt)
        reading = (raw or {}).get("reading") if isinstance((raw or {}).get("reading"), dict) else None
        if reading is None or SP.problems(reading, question):
            res = X.Result("not_established", "unread", sentence="The question could not be read into a checked form.")
            return _finish(out, None, res, run, X.Scope(), meter, t0)
    spec = SP._build(reading, question, history)
    if spec.operation == "describe":
        res = X.Result("freeform", "describe", sentence="Free-text route: this question asks for no number.")
        return _finish(out, spec, res, run, X.Scope(), meter, t0)
    per = {str(s.get("source")): s for s in raw.get("sources") or [] if isinstance(s, dict)}

    def one(rid: str) -> B.Bound:
        reply = per.get(rid)
        if reply is None:
            return B.Bound(rid, False, problems=["the reading gave no entry for this source"])
        return B.bind(spec, run.region(rid), _Replay(meter, reply))
    with ThreadPoolExecutor(3) as pool:
        for rid, b in zip(rids, pool.map(one, rids), strict=True):
            run.bound[rid] = b
    run.steps.append({"action": "read", "regions": rids, "relevant": [r for r in rids if run.bound[r].relevant]})
    scope = run.scope(spec, given is not None)
    res = X.run(spec, run.records(), scope)
    return _finish(out, spec, res, run, scope, meter, t0)


def _limits():
    from evqa.compiler.pipeline import Limits
    return Limits()
