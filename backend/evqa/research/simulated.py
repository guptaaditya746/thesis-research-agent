"""A simulated junior researcher for the protocol dialogue (a stress test, not a human study).

    p, log = junior_interview(question, meter)

A model plays a junior researcher: vague, short, sometimes with a naive hypothesis or an unneeded restriction.
It sees only the question and what the protocol dialogue shows; never the documents, gold or validation data.
It replies once to the proposed protocol, then accepts. The result is labelled authoring "simulated-junior";
it is never reported as human-in-the-loop evaluation.
"""
from __future__ import annotations

import json
from typing import Any

from evqa.research import protocol as PR

VERSION = "junior-researcher-v1"

PERSONA = """You play a junior researcher (first-year student) who asked a question and now sees a proposed \
investigation plan. You have not read the documents and know only the general idea of the field.

# Input
question: your question. plan: the proposed plan and any questions it asks you.

# Output: one JSON object and nothing else
{"reply": "<what you type back, 1-3 short sentences>"}

# How you behave
- Answer the plan's questions briefly; you may be vague or unsure ("I think...", "not sure, maybe both").
- Often add one naive belief as if it were true (e.g. "the newer method is surely better"), or one restriction
  that is not really needed (e.g. "only look at the main experiment").
- Sometimes misunderstand a term in the plan.
- Never invent document contents, numbers or study names.

# Examples
question: "What germination rate did cold-stored seeds reach?" plan asks: "Which storage temperature?"
{"reply": "Not sure, the cold one I guess. I think cold storage always helps germination."}
question: "Does drip irrigation outperform sprinklers?" plan asks: "Yield, water use, or both?"
{"reply": "Yield mostly. Just check the big field study, the small ones don't matter much."}
"""


def junior_interview(question: str, meter: Any) -> tuple[PR.Protocol | None, dict[str, Any]]:
    shown: list[str] = []
    replies = iter(["persona", "accept", "n"])

    def read(prompt: str) -> str:
        step = next(replies)
        if step != "persona":
            return step
        got = meter.ask("junior", PERSONA + f"\n# Input\nquestion: {json.dumps(question)}\nplan:\n" + "\n".join(shown) + "\n")
        reply = str((got or {}).get("reply", "")).strip() if isinstance(got, dict) else ""
        return reply or "accept"

    p, log = PR.interview(question, meter, read=read, show=shown.append, max_rounds=1, authoring="simulated-junior")
    log["persona_version"] = VERSION
    return p, log
