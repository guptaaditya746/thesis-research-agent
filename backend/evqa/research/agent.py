"""The bounded investigation: a model looks at the corpus through the toolkit and finishes through code.

    out = investigate("q1", question, docs, meter)                       # tools + evidence execution
    out = investigate("q1", question, docs, meter, mode="free")          # tools, answer written by the model
    out = investigate("q1", question, docs, meter, limits=Limits(turns=1))   # compact path: start context only

One turn = one model call that returns up to `calls` tool calls. The start context (papers the question names by
title, the best word-search hits, the first tables and paragraphs in full) is made by code, so an easy question
can be finished in the first turn. Nothing is classified up front: the operation is chosen when the model computes
and can be changed on any turn.

State that is kept and returned: every turn (note, calls, results), what was read (`seen`), every search, every
computation with its checks. Stopping: an accepted answer; or the last turn, where only compute and answer are run;
or the turn limit, which gives status "exhausted" with the last computation shown as unconfirmed. In "execute" mode
an answer is one of: successful computation(s) ("use"), a bounded nothing ("none"), or quoted sentences ("points").
A computation whose checks failed cannot be used. A reply that is only an answer object (without the note/calls
wrapper) is taken as that answer. A call that cannot be run comes back as a message, never as a crash. To keep the
prompt small, the search previews of the start context are shown on the first turn only. Limits are settings
(`Limits`), not constants of the design.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

from evqa.compiler.calls import Meter
from evqa.research import execute as X
from evqa.research.index import Index
from evqa.research.structure import Doc, Para, Table
from evqa.research.tools import Toolkit, clip

VERSION = "investigate-v6"


@dataclass
class Limits:
    turns: int = 8
    calls: int = 4               # tool calls per turn
    start_hits: int = 8
    start_tables: int = 2
    start_texts: int = 3
    result_chars: int = 6500


LOOK = """# Tools for looking (each returns source content with ids)
{"tool": "search", "query": "words", "paper": "P4", "kind": "table"}   ranked word search; "paper" and "kind" (table, text, figure) are optional
{"tool": "find", "text": "exact words", "paper": "P4"}   which papers and objects hold exactly these words (good for names); "paper" is optional
{"tool": "find", "all": ["name A", "name B"]}  the objects that hold every one of these exact texts together
{"tool": "outline", "paper": "P4"}             the sections, tables and figures of one paper; without "paper": all papers
{"tool": "read", "id": "P4/T2"}                one object in full: a table, a section (P4/s3.1), a paragraph (P4/p17), a figure (P4/G1)
{"tool": "raw", "id": "P4/T2"}                 the untouched source text of an object; use it when a table view says BROKEN or UNREAD"""

HEAD = """You answer a question about a set of research papers by looking things up with tools. You never copy a \
number: you point at it by its id; code fetches it, checks it and computes.

# How a turn works
Reply with one JSON object and nothing else:
{"note": "<one line: what is established, what is still open>", "calls": [<up to <<calls>> calls>]}
You then see the results and get another turn. You have <<turns>> turns in all. Everything in the start context has \
been shown to you in full unless it is marked as a preview, so you may point at it at once.

<<look>>

# Tool for computing (code does the work; results are numbered k1, k2, k3 ... in the order you ask)
{"tool": "compute", "op": "value", "refs": ["P4/T2/r3c2"], "scope": {"papers": ["P4"]}}
{"tool": "compute", "op": "difference", "refs": ["P4/T2/r3c2", "P4/T2/r1c2"], "abs": false, "scope": {"papers": ["P4"]}}
{"tool": "compute", "op": "extreme", "direction": "max", "position": 1, "scope": {"tables": ["P4/T2"]},
 "select": [{"table": "P4/T2", "column": "c2", "rows": "all", "except": {"r8": "note ‡: grown under glass"},
             "unknown": {"r5": "the paper does not say how this row was grown"}}]}
{"tool": "compute", "op": "extreme", "direction": "max", "refs": ["P4/T2/r1c2", "P4/T2/r4c2"], "scope": {"papers": ["P4"]}}
{"tool": "compute", "op": "filter", "bound": {"op": ">=", "number": "40"}, "select": [...], "scope": "all"}    ("count" works the same)
{"tool": "compute", "op": "list", "select": [...], "scope": "all"}       which rows have a value at all
{"tool": "compute", "op": "trend", "by": "c1", "select": [{"table": "P4/T5", "column": "c2", "rows": "all"}], "scope": {"papers": ["P4"]}}
     how the values of one column change along the steps in column "by" (a year, a size, a count); code names the direction
Pointing: a cell is P4/T2/r3c2 (add :spread, :low or :high for the number after ± or inside [low, high]); a number in \
a paragraph is P4/p17#2 (the tag #2 in the paragraph view); a cell of a BROKEN row is P4/T2/r4x3 (third cell as \
written; the result is then marked as qualified).
Scope: "all", {"papers": ["P4"]} or {"tables": ["P4/T2"]}.
Fields code may ask for (each reason must be a short phrase taken from the source, never one word):
  "others": {"P4/T2/r8c2": "<why this second report does not count>"}     for value, difference and named extreme
  "considered": {"P7/T3": "<why this table is not part of the ranking>"}  for whole columns
  "same_measure": "<why two columns with different headers hold the same measure>"
  "why_outside": "<why evidence from a paper the question does not name is needed>"
  "alias": [{"name": "<as in the question>", "label": "<as in the table>", "evidence": "P4/p9", "quote": "<holds both>"}]

# Finishing (the last call of a turn)
{"tool": "answer", "use": "k2"}             the result of a computation is the answer ("last" = your newest computation)
{"tool": "answer", "use": ["k2", "k3"]}     several results together, when the question asks for more than one thing
{"tool": "answer", "none": {"reason": "not_reported", "terms": ["<name from the question>", "<another>"],
  "inspected": ["P4/T2", "P4/p17"], "closest": ["P4/T2/r3c4"], "say": "<one line, no new numbers>", "scope": {"papers": ["P4"]}}}
     reasons: not_found (a name of the question stands nowhere), not_reported (the things exist, the asked value is not given),
     only_in_figure (a figure shows it, no text gives the number; put the figure id under inspected),
     other_measure_only (only another measure, cut-off or condition is given), unclear
{"tool": "answer", "points": [{"say": "<one sentence>", "evidence": "P4/p17", "quote": "<at least four words copied exactly from P4/p17>"}]}
     only for questions that ask how something was done or to describe it; each sentence needs its own quote from a
     paragraph you were shown; a number in "say" must be in its quote

# Rules
1. Read before you point. An id can be used only after its object was shown to you in full. A preview is not enough.
2. Scope. If the question names a paper or a table, declare exactly that and take values only from inside it. If it \
names none, declare "all"; code then tells you which other cells or tables speak about the same thing, and you add \
them or dismiss each with a reason.
3. Highest, lowest, n-th, "which ... reach at least", "which ... are reported": give the whole column with \
"rows": "all". Set a row aside under "except" only with a reason taken from the source (its label, mark, note, group \
name, the caption, or a sentence of the paper). Never drop a row by leaving it out.
4. Conditions. A row meets a condition only if the paper says so: on the row (label, mark, note, group), in the \
caption, or by a general statement in the text; read the paper's setup section to find such statements before you \
decide. If the paper says nothing about a row's condition, put the row under "unknown"; do not guess.
5. A mark or an added word on a label, such as ‡ or "(pilot)", is a condition of the same thing, not another thing. \
If the question does not say which condition is meant, do one of two things, never hide a row: point at all of them \
in one "value" computation, or point at the plain row and dismiss the marked ones under "others" with the reason.
6. Names. Two different names are two different things unless the paper says they are the same. If a table uses a \
short name, find the sentence that defines it and read it.
7. Never answer a question about one measure, cut-off or unit with numbers of another: that is "other_measure_only".
8. When the asked value is not there, answer "none"; a nearby value goes under "closest", never into the answer. \
Get the list with {"tool": "find", "all": [the names]}, read what is on it, then answer. Do not search beyond it.
9. If a computation fails its checks, the message says what is missing. Supply that; do not narrow the scope or \
change the question to get around it.
10. Stop when you can: as soon as a computation succeeds and nothing you were shown contradicts it, answer in the \
same turn. On your last turn only "compute" and "answer" are run.

# Examples (another field; they show the form, not your papers)
A. Question: Which wheat variety has the highest yield without irrigation in "Wheat at Ostby"?
Shown: P9/T3 with columns c1 Variety | c2 Yield (t/ha); rows r1 Alva | 6.1, r2 Borg ‡ | 7.4, r3 Cila | 6.8; note n1 ‡ \
irrigated plot; and P9/p12 "All plots were rain-fed except where marked."
{"note": "Table 3 has the yields; note ‡ marks the irrigated row; p12 covers the others.", "calls": [
 {"tool": "compute", "op": "extreme", "direction": "max", "position": 1, "scope": {"papers": ["P9"]},
  "select": [{"table": "P9/T3", "column": "c2", "rows": "all", "except": {"r2": "note ‡: irrigated plot"}}]},
 {"tool": "answer", "use": "k1"}]}
B. Question: What yield does Borg reach in "Wheat at Ostby"?  (the table has r2 Borg ‡ | 7.4 and r5 Borg | 6.6)
{"note": "Borg has a plain row and an irrigated row; the question does not say which.", "calls": [
 {"tool": "compute", "op": "value", "refs": ["P9/T3/r5c2", "P9/T3/r2c2"], "scope": {"papers": ["P9"]}},
 {"tool": "answer", "use": "k1"}]}
C. Question: What protein content does Cila have?  (no paper named; nothing shown gives protein for Cila)
Turn 1: {"note": "No protein value for Cila shown yet.", "calls": [{"tool": "find", "all": ["Cila", "protein"]}]}
Turn 2, after reading the two objects on the list: {"note": "Both read; neither gives it.", "calls": [
 {"tool": "answer", "none": {"reason": "not_reported", "terms": ["Cila", "protein"], "inspected": ["P9/T3", "P9/p20"],
  "closest": [], "say": "Cila is listed with yield and straw length only.", "scope": "all"}}]}
D. Question: How were the plots in "Wheat at Ostby" laid out and harvested?
{"note": "p8 and p9 describe it.", "calls": [{"tool": "answer", "points": [
 {"say": "The plots were laid out in four randomised blocks.", "evidence": "P9/p8", "quote": "laid out in four randomised blocks"},
 {"say": "They were harvested by hand at full ripeness.", "evidence": "P9/p9", "quote": "harvested by hand at full ripeness"}]}]}
"""

FREE = """You answer a question about a set of research papers by looking things up with tools: find where the \
papers speak about the question, read those places, then answer.

# How a turn works
Reply with one JSON object and nothing else:
{"note": "<one line: what is established, what is still open>", "calls": [<up to <<calls>> calls>]}
You then see the results and get another turn. You have <<turns>> turns in all. Everything in the start context has \
been shown to you in full unless it is marked as a preview; you need not read it again.

<<look>>

# Finishing (the last call of a turn)
{"tool": "answer", "text": "<the answer in one or two sentences>", "values": ["<only the number(s) that ARE the answer>"],
 "names": ["<only the name(s) that ARE the answer, as printed in the row>"], "evidence": ["P4/T2/r3c2", "P4/p17"],
 "none": false, "qualified": false}
"values": for a difference give only the difference, not the two numbers it comes from; for "which ... has the highest" \
give only the winner's value; for "how does it change" give the values in the order of the steps and put one word for \
the direction into "names" (rising, falling, peak, dip, flat or mixed); leave it empty when the answer is a description. "names": only the thing the question \
asks for, not other names from the same row; leave it empty when the answer is a number.
"evidence": cell ids (P4/T2/r3c2) or paragraph ids (P4/p17) that hold the numbers and statements the answer rests on; \
a whole table is not evidence. "none": true when the papers do not give what is asked (say why in "text", leave \
"values" empty). "qualified": true when the answer holds only with a limit you state in "text" (for example a row \
whose condition the paper does not state could change it).

# Rules
1. A preview is not the evidence: read the object before you rely on it.
2. If the question names a paper or a table, use only that. If it names none, look for every paper that reports the thing.
3. For highest, lowest, n-th and "which ... reach at least" look at every row of the column, not only the rows a search showed.
4. A row meets a condition only if the paper says so (label, mark, note, group, caption, or a general statement in the \
text). If the paper is silent, say so in the answer and set "qualified".
5. A mark or an added word on a label is a condition of the same thing. If the question does not say which condition \
is meant, give all the values, or give the plain one and say that the other exists.
6. Two different names are two different things unless the paper says they are the same.
7. Never answer a question about one measure, cut-off or unit with numbers of another.
8. Stop when you can. On your last turn the only call allowed is "answer".
"""


def start_context(kit: Toolkit, question: str, lim: Limits) -> tuple[str, str]:
    """(what stays in every turn's prompt, the search previews shown on the first turn only)"""
    titled = kit.index.titled(question)
    scope = titled or None
    hits = kit.index.search(question, scope or kit.only, None, lim.start_hits + 6)
    kit.searches.append({"tool": "start", "query": question, "paper": scope, "hits": [h_.id for h_ in hits]})
    keep = ["Papers the question names by title: " + "; ".join(kit.head(p) for p in titled) if titled
            else "The question names no paper by its title."]
    full_t = [h_.id for h_ in hits if h_.kind == "table"][:lim.start_tables]
    full_p = [h_.id for h_ in hits if h_.kind == "text"][:lim.start_texts]
    previews = ("Best word-search hits for the question (PREVIEWS only; read an object before relying on it):\n"
                + kit.search(question, scope, None, lim.start_hits))
    kit.searches.pop()
    for oid in full_t + full_p:
        keep.append("Shown in full:\n" + kit.read(oid))
    return "\n\n".join(keep), previews


def _evidence(kit: Toolkit, ids: list[str]) -> list[dict[str, Any]]:
    out = []
    for ref in ids:
        r = X.resolve(kit, ref)
        if isinstance(r, X.Rec):
            got = kit.obj(r.obj)
            c = got[1].cell(r.row, r.col) if got and isinstance(got[1], Table) and r.col else None
            out.append({"ref": ref, "paper": r.paper, "start": c.start if c else r.start, "end": c.end if c else r.end})
            continue
        got = kit.obj(str(ref))
        if got and isinstance(got[1], Para):
            out.append({"ref": ref, "paper": got[1].paper, "start": got[1].start, "end": got[1].end})
        elif got and isinstance(got[1], Table):
            out.append({"ref": ref, "paper": got[1].paper, "start": got[1].start, "end": got[1].end, "whole_table": True})
    return out


def as_calls(reply: Any) -> list[dict[str, Any]] | None:
    """The calls of a model reply. A bare answer object (no note/calls wrapper) is taken as one answer call."""
    if not isinstance(reply, dict):
        return None
    if isinstance(reply.get("calls"), list):
        return [c for c in reply["calls"] if isinstance(c, dict)]
    if reply.get("tool"):
        return [reply]
    if any(k in reply for k in ("use", "none", "points", "text", "values", "names")):
        return [{"tool": "answer", **reply}]
    return None


def investigate(qid: str, question: str, docs: dict[str, Doc], meter: Meter, *, index: Index | None = None,
                limits: Limits | None = None, mode: str = "execute", only: list[str] | None = None,
                start: tuple[str, str] | None = None) -> dict[str, Any]:
    """`start` replaces the code-made start context (controlled runs): (kept text, first-turn previews); nothing in
    it counts as read."""
    lim = limits or Limits()
    kit = Toolkit(docs, index, only)
    t0 = time.monotonic()
    head = (HEAD if mode == "execute" else FREE).replace("<<look>>", LOOK).replace("<<calls>>", str(lim.calls)).replace("<<turns>>", str(lim.turns))
    kept, previews = start if start is not None else start_context(kit, question, lim)
    trace: list[dict[str, Any]] = []
    computes: dict[str, dict[str, Any]] = {}
    final: dict[str, Any] | None = None
    for turn in range(1, lim.turns + 1):
        last = turn == lim.turns
        log = ""
        for t in trace:
            log += f"\n## Turn {t['turn']}\nYour reply: {json.dumps({'note': t['note'], 'calls': [c['call'] for c in t['calls']]}, ensure_ascii=False)}\nResults:\n"
            log += "\n".join(f"[{i}] {c['result']}" for i, c in enumerate(t["calls"], 1)) + "\n"
        good = [k for k, v in computes.items() if v["status"] != "failed"]
        now = (f"This is turn {turn} of {lim.turns}."
               + (f" Your next computation will be k{len(computes) + 1}." if mode == "execute" else "")
               + (f" {good[-1]} succeeded: if nothing you were shown contradicts it, answer now." if good else "")
               + (" It is your last turn: no more looking; end it with \"answer\"." if last else "")
               + " Reply with the JSON object.")
        prompt = (f"{head}\n# Question\n{question}\n\n# Start context (made by code from a word search)\n{kept}\n"
                  + (f"\n{previews}\n" if turn == 1 and previews else "")
                  + (f"\n# What you did so far\n{log}" if log else "") + f"\n# Now\n{now}")
        reply = meter.ask("turn", prompt)
        entry: dict[str, Any] = {"turn": turn, "note": "", "calls": []}
        trace.append(entry)
        calls = as_calls(reply)
        if calls is None:
            entry["calls"].append({"call": {}, "result": "your reply was not the JSON object {\"note\": ..., \"calls\": [...]}"})
            continue
        entry["note"] = str(reply.get("note", ""))[:600]
        for call in calls[:lim.calls + 1]:
            tool = call.get("tool")
            try:
                if tool == "answer":
                    final, msg = _finish(kit, call, computes, question, mode, last)
                    entry["calls"].append({"call": call, "result": msg})
                    break
                if last and not (tool == "compute" and mode == "execute"):
                    entry["calls"].append({"call": call, "result": "not run: on the last turn only compute and answer are allowed"})
                elif tool == "compute" and mode == "execute":
                    res = X.compute(kit, call, question)
                    kid = f"k{len(computes) + 1}"
                    computes[kid] = res
                    msg = (f"{kid} FAILED its checks, it cannot be used as an answer:\n- " + "\n- ".join(res["problems"])) if res["status"] == "failed" \
                        else f"{kid} status {res['status']}: {res['sentence']}"
                    entry["calls"].append({"call": call, "result": clip(msg, 3000), "compute": kid})
                else:
                    entry["calls"].append({"call": call, "result": clip(kit.call(call), lim.result_chars)})
            except Exception as e:  # noqa: BLE001 - a malformed call must come back as a message, not end the question
                entry["calls"].append({"call": call, "result": f"the call could not be run ({type(e).__name__}: {e}); check its fields"})
        if final is not None:
            break
    if final is None:
        good = [k for k, v in computes.items() if v["status"] != "failed"]
        final = {"status": "exhausted", "values": [], "names": [], "used": [], "checks": [],
                 "sentence": f"No answer was established within {lim.turns} turn(s)."
                             + (f" Last computation, not confirmed as the answer: {computes[good[-1]]['sentence']}" if good else "")}
    ev = final.pop("evidence", None)
    if ev is None:
        ev = [{"ref": u.get("ref"), "paper": u.get("paper"), "start": u.get("start"), "end": u.get("end")} for u in final.get("used", [])]
    return {"qid": qid, "question": question, "mode": mode, "version": VERSION, "status": final["status"],
            "qualified": bool(final.get("qualified")) or final["status"] == "qualified",
            "sentence": final["sentence"], "values": final.get("values", []), "names": final.get("names", []),
            "evidence": ev, "result": final, "turns": len(trace), "trace": trace, "seen": sorted(kit.seen),
            "start_context": {"kept": kept, "previews": previews},
            "searches": kit.searches, "computes": {k: {"status": v["status"], "sentence": v.get("sentence", ""),
                                                      "problems": v.get("problems", [])} for k, v in computes.items()},
            "cost": meter.totals(), "seconds": round(time.monotonic() - t0, 1)}


def _strings(x: Any) -> list[str]:
    return [str(v) for v in x] if isinstance(x, list) else [str(x)] if x not in (None, "") else []


def _finish(kit: Toolkit, call: dict[str, Any], computes: dict, question: str, mode: str, last: bool = False) -> tuple[dict[str, Any] | None, str]:
    """An answer call -> (final result or None when it is not accepted, message for the model)."""
    if mode != "execute":
        none = call.get("none") is True or str(call.get("none")).strip().lower() == "true"
        qual = call.get("qualified") is True or str(call.get("qualified")).strip().lower() == "true"
        return ({"status": "none" if none else "qualified" if qual else "answered", "qualified": qual, "sentence": str(call.get("text", "")),
                 "values": _strings(call.get("values")), "names": _strings(call.get("names")), "used": [], "checks": [],
                 "evidence": _evidence(kit, _strings(call.get("evidence")))}, "answer taken")
    if "use" in call:
        ids = _strings(call["use"])
        if not ids:
            return None, "\"use\" names no computation"
        if ids == ["last"]:
            ids = [list(computes)[-1]] if computes else []
        parts = [computes.get(k) for k in ids]
        for k, res in zip(ids, parts, strict=True):
            if res is None:
                return None, f"there is no computation {k!r} (you have: {', '.join(computes) or 'none'})"
            if res["status"] == "failed":
                return None, f"{k} failed its checks and cannot be the answer; fix the computation or answer another way"
        if not parts:
            return None, "there is no computation yet"
        if len(parts) == 1:
            status = {"ok": "answered", "several": "several", "tie": "tie", "qualified": "qualified"}[parts[0]["status"]]
            return {**parts[0], "status": status}, "answer accepted"
        worst = next((x for x in ("qualified", "tie", "several") if any(p["status"] == x for p in parts)), "answered")
        names: list[str] = []
        for p in parts:
            names += [x for x in p.get("names", []) if x not in names]
        return {"status": worst, "op": "combined", "parts": ids, "checks": [c for p in parts for c in p["checks"]],
                "qualified": any(p.get("qualified") or p["status"] == "qualified" for p in parts),
                "values": [v for p in parts for v in p.get("values", [])], "names": names,
                "used": [u for p in parts for u in p.get("used", [])],
                "considered": [u for p in parts for u in p.get("considered", [])],
                "dismissed": [u for p in parts for u in p.get("dismissed", [])],
                "sentence": " ;; ".join(f"({k}) {p['sentence']}" for k, p in zip(ids, parts, strict=True))}, "answer accepted"
    if isinstance(call.get("none"), dict):
        res = X.absent(kit, call["none"], question, last)
        if res["status"] == "failed":
            return None, "the \"none\" answer is not accepted yet:\n- " + "\n- ".join(res["problems"])
        return res, "answer accepted"
    if isinstance(call.get("points"), list):
        res = X.points(kit, call, question)
        if res["status"] == "failed":
            return None, "the points are not accepted yet:\n- " + "\n- ".join(res["problems"])
        return {**res, "status": "answered"}, "answer accepted"
    return None, 'an answer is {"use": "k1"}, {"none": {...}} or {"points": [...]}'
