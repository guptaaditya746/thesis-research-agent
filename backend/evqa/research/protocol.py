"""Investigation protocols: drafted from the question alone, optionally edited by a researcher, then frozen.

    draft = author(question, guidance, meter)                     # LLM draft (+ clarification questions)
    p = freeze(draft, question, authoring="llm")                  # LLM-authored, auto-approved
    p, log = interview(question, meter)                           # terminal dialogue with a researcher

Corpus isolation is by construction: nothing in this module receives a corpus, a path or a tool. The functions take
strings and a model meter only; the engine builds its tools only after it holds a frozen protocol (or none).
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from evqa.research import prompts as P

SCHEMA = "protocol-v1"
LISTS = ("evidence_requirements", "comparison_criteria", "researcher_hypotheses", "completion_criteria", "changes_vs_question")


def normalize(d: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """A drafted protocol -> (clean dict, problems). Only objective and subquestions are required."""
    problems: list[str] = []
    obj = str(d.get("objective") or "").strip()
    if not obj:
        problems.append("objective is empty")
    sqs = []
    for i, s in enumerate(d.get("subquestions") or [], 1):
        q = str((s or {}).get("question", "")).strip() if isinstance(s, dict) else str(s).strip()
        if q:
            sqs.append({"id": f"SQ{i}", "question": q, "required": bool(s.get("required", True)) if isinstance(s, dict) else True})
    if not sqs:
        problems.append("no subquestions")
    out: dict[str, Any] = {"objective": obj, "subquestions": sqs}
    for k in LISTS:
        v = d.get(k) or []
        out[k] = [x for x in v if x] if isinstance(v, list) else [str(v)]
    sc = d.get("scope") if isinstance(d.get("scope"), dict) else {}
    out["scope"] = {k: [str(x) for x in (sc.get(k) or []) if x] for k in ("include", "exclude", "limitations")}
    out["uncertainty_handling"] = str(d.get("uncertainty_handling") or "")
    out["clarifications"] = [c for c in (d.get("clarifications") or []) if isinstance(c, dict) and c.get("question")][:3]
    return out, problems


@dataclass(frozen=True)
class Protocol:
    """An approved, immutable protocol. `body` is stored as canonical JSON so nothing can change it in place."""
    protocol_id: str
    version: int
    original_question: str
    authoring: str                 # "llm" | "human" | "simulated-junior" (a model playing a researcher)
    body_json: str
    approved_at: float
    amendments: tuple = field(default=())

    @property
    def body(self) -> dict[str, Any]:
        return json.loads(self.body_json)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.body_json.encode()).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        return {"schema": SCHEMA, "protocol_id": self.protocol_id, "version": self.version,
                "original_question": self.original_question, "authoring": self.authoring, "status": "approved",
                "approval_type": {"human": "human", "simulated-junior": "simulated"}.get(self.authoring, "automatic"), "approved_at": self.approved_at,
                "sha256": self.sha256, **self.body, "amendments": list(self.amendments)}

    def prompt_text(self) -> str:
        b = self.body
        return P.PROTOCOL_BLOCK.replace("<<authoring>>", "researcher" if self.authoring in ("human", "simulated-junior") else "a model, from the question alone") \
            .replace("<<protocol>>", json.dumps(b, ensure_ascii=False, indent=1))


def freeze(draft: dict[str, Any], question: str, authoring: str, version: int = 1) -> Protocol:
    body, problems = normalize(draft)
    if problems:
        raise ValueError("protocol cannot be frozen: " + "; ".join(problems))
    body.pop("clarifications", None)
    canon = json.dumps(body, ensure_ascii=False, sort_keys=True)
    pid = "PR-" + hashlib.sha256((question + canon).encode()).hexdigest()[:10]
    return Protocol(pid, version, question, authoring, canon, time.time())


def author(question: str, guidance: str, meter: Any, *, ask_clarifications: bool = True) -> dict[str, Any]:
    """One model call: the draft protocol. Retries once with the problems when the draft is unusable."""
    prompt = P.PROTOCOL_AUTHOR.replace("<<noclar>>", "" if ask_clarifications else "; here always []") \
        + f"\n# Input\nquestion: {json.dumps(question)}\nguidance: {json.dumps(guidance or '')}\n"
    for _ in range(2):
        reply = meter.ask("protocol", prompt)
        draft, problems = normalize(reply if isinstance(reply, dict) else {})
        if not problems:
            if not ask_clarifications:
                draft["clarifications"] = []
            return draft
        prompt += f"\nYour last reply was not usable: {'; '.join(problems)}. Reply with the complete JSON object.\n"
    raise RuntimeError("protocol author gave no usable protocol")


def revise(question: str, draft: dict[str, Any], reply_text: str, meter: Any) -> dict[str, Any]:
    prompt = (P.PROTOCOL_REVISE + f"\n# Input\nquestion: {json.dumps(question)}\ncurrent protocol:\n"
              + json.dumps(draft, ensure_ascii=False, indent=1) + f"\nresearcher's reply: {json.dumps(reply_text)}\n")
    got = meter.ask("protocol_revise", prompt)
    new, problems = normalize(got if isinstance(got, dict) else {})
    if problems:
        raise RuntimeError("revision unusable: " + "; ".join(problems))
    new["clarifications"] = []
    return new


def render(draft: dict[str, Any]) -> str:
    lines = [f"Objective: {draft['objective']}", "Subquestions:"]
    lines += [f"  {s['id']} {'(required)' if s['required'] else '(optional)'} {s['question']}" for s in draft["subquestions"]]
    for k in LISTS:
        if draft.get(k):
            lines.append(k.replace("_", " ").capitalize() + ":")
            lines += [f"  - {x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)}" for x in draft[k]]
    for k, v in draft["scope"].items():
        if v:
            lines.append(f"Scope {k}: " + "; ".join(v))
    if draft.get("uncertainty_handling"):
        lines.append(f"Uncertainty: {draft['uncertainty_handling']}")
    return "\n".join(lines)


def interview(question: str, meter: Any, *, guidance: str = "", read: Callable[[str], str] = input,
              show: Callable[[str], None] = print, max_rounds: int = 2,
              authoring: str = "human") -> tuple[Protocol | None, dict[str, Any]]:
    """Terminal dialogue. Returns (frozen protocol, or None when the researcher switches to autonomous mode; log).
    The researcher answers 'accept', 'autonomous', or free text (answers to the questions and/or edits)."""
    t0 = time.monotonic()
    draft = author(question, guidance, meter)
    log: dict[str, Any] = {"question": question, "guidance": guidance, "drafts": [draft], "replies": [], "rounds": 0}
    while True:
        show("\n=== Proposed protocol ===\n" + render(draft))
        if draft.get("clarifications"):
            show("Questions for you:")
            for c in draft["clarifications"]:
                show(f"  {c.get('id', '?')}: {c['question']}  ({c.get('why', '')})")
        show("Type 'accept' to approve, 'autonomous' to skip the protocol, or write your answers / changes.")
        reply = read("> ").strip()
        log["replies"].append(reply)
        if reply.lower() == "autonomous":
            log.update(outcome="autonomous", seconds=round(time.monotonic() - t0, 1))
            return None, log
        if reply.lower() in ("accept", "approve", "yes", "y"):
            break
        if log["rounds"] >= max_rounds:
            show("(Round limit reached: type 'accept' or 'autonomous'.)")
            continue
        log["rounds"] += 1
        draft = revise(question, draft, reply, meter)
        log["drafts"].append(draft)
    changed = read("Did the protocol change the meaning of your original question? [y/N] ").strip().lower().startswith("y")
    p = freeze(draft, question, authoring)
    log.update(outcome="approved", seconds=round(time.monotonic() - t0, 1), meaning_changed=changed,
               modifications=len(log["drafts"]) - 1, protocol=p.to_dict())
    return p, log
