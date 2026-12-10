"""Question -> Spec: what a reported number must meet to count, and what code has to do with the numbers.

One model call (ReadQuestion), checked by code; one repair call with the failed checks when a check fails. The Spec
is a working reading, not a final classification: pipeline.py asks again with the binder's remark when the sources
show that a need was misread (`revise`).

Contract (docs/prompt-writing.md)
- Purpose: turn the question into separate requirements ("needs"), the alternatives it compares ("options") and
  one operation for code. It does not answer and sees no paper.
- Input: the question text.
- Output: Spec (below). Accepted when every quote is in the question, there is exactly one measure need (unless
  the operation is "describe"), ids are unique, a difference has exactly two options and an extreme a direction.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from evqa.compiler.calls import Meter

VERSION = "read-question-v2 (8 Dec 2026)"   # v1: runs/compiler/dev1, dev2
OPERATIONS = ("lookup", "difference", "extreme", "list", "series", "describe")
ROLES = ("measure", "thing", "condition")

PROMPT = """Task: read one research question and write down what a correct answer needs. Do not answer it. Reply with one JSON object and nothing else.

Output JSON
{"operation": "lookup" | "difference" | "extreme" | "list" | "series" | "describe",
 "needs": [{"id": "q1", "role": "measure" | "thing" | "condition", "text": "...", "quote": "..."}],
 "vary": {"what": "...", "options": [{"id": "o1", "text": "...", "quote": "..."}]} or null,
 "direction": "higher" | "lower" | null,
 "position": 1,
 "scope": "",
 "left_out": ""}

Definitions
- needs: everything that must hold for a reported number to count. One entry per separate requirement. role "measure": what is measured (one entry, the bare name of the measure; only a "list" question that asks about any result at all, such as "which varieties were tested on clay?", has no measure entry). role "thing": the system, group, material or item the number is about, when the question fixes it. role "condition": any circumstance the question fixes (where it was measured, with which configuration, at which stage, for which group, in which year). Never join two requirements in one entry: a measure "on" a test bed is a measure need and a condition need.
- quote: the words of the question the entry comes from, copied exactly. text: the same requirement in a few plain words.
- vary: what differs between the numbers the answer compares or lists; null when the answer is one number. what: the kind of thing that varies, in a few words ("variety", "school year", "annealing temperature"). options: the alternatives the question names, in the question's order (for a difference: first the starting one, then the end one); [] when it names none.
- Something that is an option is not also a need.
- operation: "lookup" = one number. "difference" = how much a number changes between two named options ("by how much", "how large is the gap", "from A to B"). "extreme" = which one is highest, lowest, best, or second (named options or not). "list" = name all things or values for which something is reported. "series" = how a number develops along an ordered amount when no two end points are named. "describe" = only for questions that reported numbers cannot decide: why something happened, how a method works, what the authors conclude or recommend. A question that asks how long, how many, how much, whether a number changes, or whether sources agree on a number is never "describe". "Does X change the score?" is a "difference" between without X and with X. "Do the reports agree on the score of Z?" is a "lookup" of that score (code shows every reported value).
- direction and position: for "extreme" only. "higher" when the largest value wins, "lower" when the smallest wins. position 1 = the top one, 2 = the second.
- scope: where the question says to look ("in Table 3", "in the Brandt study", "across all papers"), copied; "" when it does not say.
- left_out: a part of the question that the operation cannot give (for example "and is the change significant?"), copied; "" when the operation covers the whole question.

Examples (other fields; the form matters, not the topic)
1) "What grain yield did variety Kora give on clay soil in 2019?"
{"operation":"lookup","needs":[{"id":"q1","role":"measure","text":"grain yield","quote":"grain yield"},{"id":"q2","role":"thing","text":"variety Kora","quote":"variety Kora"},{"id":"q3","role":"condition","text":"clay soil","quote":"on clay soil"},{"id":"q4","role":"condition","text":"year 2019","quote":"in 2019"}],"vary":null,"direction":null,"position":1,"scope":"","left_out":""}
2) "At rural schools, by how much does the pupils' reading score move between term 1 and term 3?"
{"operation":"difference","needs":[{"id":"q1","role":"measure","text":"reading score","quote":"reading score"},{"id":"q2","role":"condition","text":"rural schools","quote":"At rural schools"}],"vary":{"what":"term","options":[{"id":"o1","text":"term 1","quote":"term 1"},{"id":"o2","text":"term 3","quote":"term 3"}]},"direction":null,"position":1,"scope":"","left_out":""}
3) "After aging at 200 C, which alloy has the second-highest tensile strength?"
{"operation":"extreme","needs":[{"id":"q1","role":"measure","text":"tensile strength","quote":"tensile strength"},{"id":"q2","role":"condition","text":"aged at 200 C","quote":"After aging at 200 C"}],"vary":{"what":"alloy","options":[]},"direction":"higher","position":2,"scope":"","left_out":""}
4) "Name every variety for which a protein content on sandy soil is reported in any of the reports."  (confusing: the measure is "protein content"; "on sandy soil" is its own need)
{"operation":"list","needs":[{"id":"q1","role":"measure","text":"protein content","quote":"protein content"},{"id":"q2","role":"condition","text":"sandy soil","quote":"on sandy soil"}],"vary":{"what":"variety","options":[]},"direction":null,"position":1,"scope":"in any of the reports","left_out":""}
5) "Of Alloy A and Alloy B, which loses less mass in the salt-spray test?"
{"operation":"extreme","needs":[{"id":"q1","role":"measure","text":"mass loss","quote":"loses less mass"},{"id":"q2","role":"condition","text":"salt-spray test","quote":"in the salt-spray test"}],"vary":{"what":"alloy","options":[{"id":"o1","text":"Alloy A","quote":"Alloy A"},{"id":"o2","text":"Alloy B","quote":"Alloy B"}]},"direction":"lower","position":1,"scope":"","left_out":""}
6) "Why do the authors think mulching helped the seedlings?"  (no number decides it)
{"operation":"describe","needs":[],"vary":null,"direction":null,"position":1,"scope":"","left_out":""}
7) "Does liming change the grain yield of Kora on sandy soil, and do the authors call the change reliable?"  (confusing: a yes/no wording that numbers decide; one part cannot be computed)
{"operation":"difference","needs":[{"id":"q1","role":"measure","text":"grain yield","quote":"grain yield"},{"id":"q2","role":"thing","text":"variety Kora","quote":"Kora"},{"id":"q3","role":"condition","text":"sandy soil","quote":"on sandy soil"}],"vary":{"what":"liming","options":[{"id":"o1","text":"without liming","quote":"liming"},{"id":"o2","text":"with liming","quote":"liming"}]},"direction":null,"position":1,"scope":"","left_out":"do the authors call the change reliable"}
8) "How long did pupils take, on average, to finish the spelling quiz?"
{"operation":"lookup","needs":[{"id":"q1","role":"measure","text":"average time to finish","quote":"How long did pupils take, on average"},{"id":"q2","role":"thing","text":"spelling quiz","quote":"the spelling quiz"}],"vary":null,"direction":null,"position":1,"scope":"","left_out":""}
9) "Which alloys were tested in the salt-spray chamber in any of the reports?"  (a list about any result: no measure entry)
{"operation":"list","needs":[{"id":"q1","role":"condition","text":"salt-spray chamber","quote":"in the salt-spray chamber"}],"vary":{"what":"alloy","options":[]},"direction":null,"position":1,"scope":"in any of the reports","left_out":""}

question: {question}
"""

REPAIR = """Your earlier reply for this task failed checks. Write the JSON again, fixing exactly these problems:
{problems}

Your earlier reply:
{reply}

"""

REVISE = """A reader of the source tables could not use this reading of the question:
{remark}

Earlier reading:
{reply}

Write the JSON again with the needs separated so that each can be compared with a table label on its own.

"""


@dataclass
class Need:
    id: str
    role: str
    text: str
    quote: str = ""


@dataclass
class Spec:
    question: str
    operation: str
    needs: list[Need] = field(default_factory=list)
    what: str = ""                       # what varies between the compared numbers ("" = nothing)
    options: list[Need] = field(default_factory=list)
    direction: str | None = None
    position: int = 1
    scope: str = ""
    left_out: str = ""                   # a part of the question the operation cannot give (said in the answer)
    history: list[dict[str, Any]] = field(default_factory=list)   # earlier readings and why they were replaced

    def items(self) -> list[Need]:
        """Needs and options: everything the binder judges."""
        return [*self.needs, *self.options]

    def as_json(self) -> dict[str, Any]:
        return {"question": self.question, "operation": self.operation,
                "needs": [vars(n) for n in self.needs], "what": self.what,
                "options": [vars(o) for o in self.options], "direction": self.direction,
                "position": self.position, "scope": self.scope, "left_out": self.left_out,
                "history": self.history,
                "prompt_version": VERSION}


def _squash(s: str) -> str:
    return re.sub(r"\W+", " ", s).strip().casefold()


def problems(raw: dict[str, Any], question: str) -> list[str]:
    """The failed code checks of a ReadQuestion reply ([] = accepted)."""
    out: list[str] = []
    op = raw.get("operation")
    if op not in OPERATIONS:
        return [f"operation must be one of {', '.join(OPERATIONS)}"]
    needs = [n for n in raw.get("needs") or [] if isinstance(n, dict)]
    vary = raw.get("vary") if isinstance(raw.get("vary"), dict) else None
    options = [o for o in (vary or {}).get("options") or [] if isinstance(o, dict)]
    q = _squash(question)
    ids = [str(x.get("id", "")) for x in [*needs, *options]]
    if len(set(ids)) != len(ids) or "" in ids:
        out.append("every need and option needs its own id")
    for x in [*needs, *options]:
        if not str(x.get("text", "")).strip():
            out.append(f"{x.get('id')}: empty text")
        if _squash(str(x.get("quote", ""))) not in q or not _squash(str(x.get("quote", ""))):
            out.append(f"{x.get('id')}: quote {x.get('quote')!r} is not copied from the question")
    for n in needs:
        if n.get("role") not in ROLES:
            out.append(f"{n.get('id')}: role must be one of {', '.join(ROLES)}")
    if op == "describe":
        return out
    measures = sum(1 for n in needs if n.get("role") == "measure")
    if measures > 1 or (measures == 0 and op != "list"):
        out.append("exactly one need must have role measure (only a list about any result has none)")
    if op == "difference" and len(options) != 2:
        out.append("a difference needs exactly two options in vary.options (start, then end)")
    if op == "extreme" and raw.get("direction") not in ("higher", "lower"):
        out.append('an extreme needs direction "higher" or "lower"')
    if op in ("extreme", "list", "series") and not str((vary or {}).get("what", "")).strip():
        out.append("vary.what is needed: say what kind of thing varies")
    if op == "lookup" and options:
        out.append("a lookup has no options; a named thing or condition is a need")
    for n in needs:                      # added after the first fresh run (f07): the prompt's rule, now checked
        for o in options:
            a, b = _squash(str(n.get("quote", ""))), _squash(str(o.get("quote", "")))
            if n.get("role") != "measure" and len(a) > 2 and len(b) > 2 and (a in b or b in a):
                out.append(f"{n.get('id')} repeats option {o.get('id')}: something that is an option is not also "
                           "a need; remove the need")
    return out


def _build(raw: dict[str, Any], question: str, history: list[dict[str, Any]]) -> Spec:
    vary = raw.get("vary") if isinstance(raw.get("vary"), dict) else {}
    try:
        position = max(1, int(raw.get("position") or 1))
    except (TypeError, ValueError):
        position = 1
    return Spec(question, raw["operation"],
                [Need(str(n["id"]), str(n["role"]), str(n["text"]).strip(), str(n.get("quote", "")))
                 for n in raw.get("needs") or []],
                str(vary.get("what") or "").strip(),
                [Need(str(o["id"]), "option", str(o["text"]).strip(), str(o.get("quote", "")))
                 for o in vary.get("options") or []],
                raw.get("direction") if raw.get("direction") in ("higher", "lower") else None, position,
                str(raw.get("scope") or ""), str(raw.get("left_out") or ""), history)


def read(question: str, meter: Meter) -> Spec | None:
    """The checked Spec of a question, or None when two tries gave nothing acceptable."""
    prompt = PROMPT.replace("{question}", question)
    raw = meter.ask("spec", prompt)
    bad = ["the reply was not one JSON object"] if raw is None else problems(raw, question)
    if bad:
        fix = REPAIR.replace("{problems}", "\n".join(f"- {b}" for b in bad)) \
            .replace("{reply}", json.dumps(raw, ensure_ascii=False))
        first = raw
        raw = meter.ask("spec_repair", fix + prompt)
        if raw is None or problems(raw, question):
            return None
        return _build(raw, question, [{"reading": first, "replaced_because": bad}])
    return _build(raw, question, [])


def revise(spec: Spec, remark: str, meter: Meter) -> Spec | None:
    """One new reading after the sources showed a misread need; None when it fails the checks or changes nothing."""
    old = {"operation": spec.operation, "needs": [vars(n) for n in spec.needs],
           "vary": {"what": spec.what, "options": [vars(o) for o in spec.options]}}
    prompt = REVISE.replace("{remark}", remark).replace("{reply}", json.dumps(old, ensure_ascii=False)) \
        + PROMPT.replace("{question}", spec.question)
    raw = meter.ask("spec_revise", prompt)
    if raw is None or problems(raw, spec.question):
        return None
    new = _build(raw, spec.question, [*spec.history, {"reading": old, "replaced_because": [remark]}])
    same = [(n.role, n.text) for n in new.items()] == [(n.role, n.text) for n in spec.items()]
    return None if same and new.operation == spec.operation else new
