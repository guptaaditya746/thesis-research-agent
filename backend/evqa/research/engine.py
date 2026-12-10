"""The shared investigation engine: one loop, one tool set, for autonomous and protocol-guided runs.

    out = run("q1", question, Path(root), meter)                          # autonomous
    out = run("q1", question, Path(root), meter, protocol=p)              # protocol-guided (p frozen beforehand)

The corpus is opened here, inside the run, and only after the gate: either an approved `Protocol` or the explicit
autonomous setting. The model sees documents only through the tools; every source text it is shown is in the
exposure ledger. The model's answer is checked by code (structure, ids, numbers); execution metadata (exposure,
calls, tokens, termination) is recorded by the runtime, never by the model.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from evqa.research import prompts as P
from evqa.research.corpus import Corpus
from evqa.research.tools import Toolkit, ToolSettings
from evqa.research.ledger import Ledger
from evqa.research.protocol import Protocol

# claude-haiku-5-5 list price per token for prompts up to 100K tokens (Anthropic API table cached 2026-11-03):
# $0.10 / 1M input, $0.50 / 1M output. An estimate: cache discounts and the >100K tier are not modelled; replies
# served from the local EVQA_LM_CACHE report no tokens and so cost 0.
PRICE = {"model": "claude-haiku-5-5", "input_per_token": 0.10e-6, "output_per_token": 0.50e-6, "source": "list price 2026-11-03"}


def cost_usd(total: dict) -> float | None:
    i, o = total.get("prompt_tokens"), total.get("completion_tokens")
    if i is None and o is None:
        return None
    return round((i or 0) * PRICE["input_per_token"] + (o or 0) * PRICE["output_per_token"], 6)


TERMINATIONS = ("completed", "budget_exhausted", "search_exhausted", "cancelled", "tool_error", "failed")


@dataclass
class Budget:
    llm_calls: int = 24            # model turns, the final answer turn included
    tool_calls: int = 80
    tokens: int = 900_000          # prompt + completion; estimated as chars/4 when the model reports none
    source_chars: int = 250_000    # characters of document text shown
    seconds: float = 1200.0
    calls_per_turn: int = 4
    reserve_calls: int = 2         # turns kept for answering (one to fix a rejected answer)
    stale_turns: int = 4           # turns without new evidence before a nudge to answer


def _tokens(meter: Any) -> int:
    t = meter.totals()["total"]
    real = int(t.get("prompt_tokens", 0) or 0) + int(t.get("completion_tokens", 0) or 0)
    est = sum(e.get("prompt_chars", 0) + len(str(e.get("reply") or "")) for e in meter.log) // 4
    return max(real, est)


def as_calls(reply: Any) -> list[dict[str, Any]] | None:
    if not isinstance(reply, dict):
        return None
    if isinstance(reply.get("calls"), list):
        return [c for c in reply["calls"] if isinstance(c, dict)]
    if reply.get("tool"):
        return [reply]
    if "answer" in reply and "claims" in reply:                 # a bare answer object
        return [{"tool": "submit_answer", "answer": reply}]
    return None


def run(qid: str, question: str, root: Path, meter: Any, *, protocol: Protocol | None = None,
        autonomous: bool | None = None, budget: Budget | None = None, settings: ToolSettings | None = None,
        config: str | None = None) -> dict[str, Any]:
    if protocol is None and autonomous is not True:
        raise PermissionError("corpus access needs an approved protocol or autonomous=True")
    if protocol is not None and not isinstance(protocol, Protocol):
        raise PermissionError("protocol must be a frozen Protocol")
    b = budget or Budget()
    t0 = time.monotonic()
    corpus = Corpus.load(root)                                   # the gate is passed: open the corpus
    ledger = Ledger()
    kit = Toolkit(corpus, ledger, settings or ToolSettings())
    p_hash = protocol.sha256 if protocol else None
    head = P.HEAD.replace("<<calls>>", str(b.calls_per_turn))
    pblock = ("\n" + protocol.prompt_text() + "\n") if protocol else ""
    trace: list[dict[str, Any]] = []
    done: set[str] = set()
    answer: dict[str, Any] | None = None
    problems: list[str] = []
    termination, error = "budget_exhausted", None
    stale, last_ev = 0, 0
    call_no = 0
    try:
        while True:
            used = len(trace)
            spent = (used >= b.llm_calls - b.reserve_calls or kit.tool_calls >= b.tool_calls
                     or _tokens(meter) >= b.tokens * 0.85 or ledger.chars_shown >= b.source_chars
                     or time.monotonic() - t0 >= b.seconds * 0.9)
            if used >= b.llm_calls or (spent and sum(1 for t in trace if t["final_turn"]) >= b.reserve_calls):
                break                                            # the reserve was used and still no answer
            now = f"Turn {used + 1}; {b.llm_calls - used} model turn(s) and {b.tool_calls - kit.tool_calls} tool call(s) left."
            if spent:
                now += " The budget is used up: submit_answer now with what you have; other tools will not run."
            elif stale >= b.stale_turns:
                now += f" The last {stale} turns found no new evidence: answer now unless one more specific search is clearly worth it."
            log = ""
            for t in trace:
                log += f"\n## Turn {t['turn']}\nYour reply: {json.dumps({'note': t['note'], 'calls': [c['call'] for c in t['calls']]}, ensure_ascii=False)}\nResults:\n"
                log += "\n".join(f"[{i}] {c['result']}" for i, c in enumerate(t["calls"], 1)) + "\n"
            prompt = (f"{head}{pblock}\n# Question\n{question}\n\n# Documents\n{len(corpus.docs)} documents, D1..D{len(corpus.docs)}; "
                      f"use list_documents to see their titles.\n" + (f"\n# What you did so far\n{log}" if log else "")
                      + f"\n# Now\n{now} Reply with the JSON object.")
            reply = meter.ask("turn", prompt)
            entry: dict[str, Any] = {"turn": used + 1, "note": "", "calls": [], "final_turn": spent}
            trace.append(entry)
            calls = as_calls(reply)
            if calls is None:
                entry["calls"].append({"call": {}, "result": 'your reply was not the JSON object {"note": ..., "calls": [...]}'})
                continue
            entry["note"] = str(reply.get("note", ""))[:600] if isinstance(reply, dict) else ""
            for c in calls[:b.calls_per_turn + 1]:
                tool = c.get("tool")
                if tool == "submit_answer":
                    ans = c.get("answer")
                    problems = kit.validate_answer(ans) if isinstance(ans, dict) else ["answer must be a JSON object"]
                    if isinstance(ans, dict) and re.search(r"\bD\d+\b", " ".join([str(ans.get("answer", ""))] + [str(c.get("text", "")) for c in ans.get("claims") or [] if isinstance(c, dict)])):
                        problems.append("answer or a claim names a document by its alias (D1, D2 ...): use a short form of its title")
                    if protocol and isinstance(ans, dict):
                        missing = [s["id"] for s in protocol.body["subquestions"] if s["id"] not in (ans.get("protocol_status") or {})]
                        if missing:
                            problems.append("protocol_status lacks " + ", ".join(missing))
                    if problems:
                        entry["calls"].append({"call": c, "result": "answer not accepted:\n- " + "\n- ".join(problems)})
                    else:
                        answer = ans
                        entry["calls"].append({"call": c, "result": "answer accepted"})
                    break
                if spent:
                    entry["calls"].append({"call": c, "result": "not run: the budget is used up; submit_answer now"})
                    continue
                key = json.dumps(c, sort_keys=True, ensure_ascii=False)
                if key in done:
                    entry["calls"].append({"call": c, "result": "not run: identical to an earlier call; its result is above"})
                    continue
                done.add(key)
                call_no += 1
                entry["calls"].append({"call": c, "result": kit.call(c, call_no)})
            if answer is not None:
                termination = "completed"
                break
            n_ev = len(ledger.all())
            stale = 0 if n_ev > last_ev else stale + 1
            last_ev = n_ev
        if answer is None and stale >= b.stale_turns:
            termination = "search_exhausted"
    except KeyboardInterrupt:
        termination = "cancelled"
    except Exception as e:  # noqa: BLE001 - recorded, not raised: one question must not stop a run
        termination, error = "failed", f"{type(e).__name__}: {e}"
    changed = corpus.changed()
    if changed:
        termination, error = "tool_error", f"documents changed during the run: {changed}"
    if protocol is not None and protocol.sha256 != p_hash:
        termination, error = "failed", "protocol changed during execution"
    tot = meter.totals()["total"]
    return {"qid": qid, "question": question, "config": config or ("protocol-" + protocol.authoring if protocol else "autonomous"),
            "version": P.AGENT_VERSION, "corpus_version": corpus.version,
            "documents": {d.alias: {"id": d.id, "sha256": d.sha256} for d in corpus.docs.values()},
            "protocol": protocol.to_dict() if protocol else None,
            "answer": answer, "answer_problems": problems if answer is None else [],
            "termination": termination, "error": error,
            "evidence": [e.to_dict() for e in ledger.all()], "calculations": ledger.calcs,
            "actions": kit.actions, "trace": trace,
            "resource": {"llm_calls": len(trace), "tool_calls": kit.tool_calls,
                         "input_tokens": tot.get("prompt_tokens"), "output_tokens": tot.get("completion_tokens"),
                         "tokens_estimated": _tokens(meter), "source_chars_shown": ledger.chars_shown,
                         "seconds": round(time.monotonic() - t0, 1), "cost_usd": cost_usd(tot), "price": PRICE},
            "budget": asdict(b), "llm_steps": meter.totals()["steps"]}
