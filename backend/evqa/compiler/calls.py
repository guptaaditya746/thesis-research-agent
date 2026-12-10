"""Model calls of the compiler prototype: one prompt in, one JSON object out, every attempt counted.

    with Meter("q1") as meter:
        out = meter.ask("spec", prompt)        # dict, or None when no attempt gave readable JSON

The calls go through evqa.lm (recorded in EVQA_LM_CACHE, slot-limited). A Meter keeps, per step name, the number of
requests, real calls, cache hits, tokens and seconds, so a run's cost is measured, not estimated.
"""
from __future__ import annotations

import json
import re
import threading
import time
import uuid
from collections import Counter
from typing import Any

from evqa import lm
from evqa.contracts import StepLLM

MODEL = StepLLM(backend="claude", model="claude-haiku-5-5", think=False)
ATTEMPTS = 3


def parse_json(text: str) -> dict[str, Any]:
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    i, j = t.find("{"), t.rfind("}")
    out = json.loads(t[i:j + 1])
    if not isinstance(out, dict):
        raise ValueError("not a JSON object")
    return out


class Meter:
    """Counts the model calls of one question, per step."""

    def __init__(self, label: str, model: StepLLM = MODEL, ask=None) -> None:
        self.label, self.model, self.fake = label, model, ask
        self.steps: dict[str, Counter] = {}
        self.seconds: Counter = Counter()
        self.log: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def ask(self, step: str, prompt: str) -> dict[str, Any] | None:
        t0 = time.monotonic()
        out, raws = None, []
        for attempt in range(ATTEMPTS):
            raw = self._once(step, prompt, attempt)
            raws.append(raw)
            try:
                out = parse_json(raw)
                break
            except (ValueError, TypeError):
                continue
        with self._lock:
            self.seconds[step] += time.monotonic() - t0
            self.log.append({"step": step, "prompt_chars": len(prompt), "attempts": len(raws), "reply": raws[-1]})
        return out

    def _once(self, step: str, prompt: str, attempt: int) -> str:
        if self.fake is not None:
            with self._lock:
                self.steps.setdefault(step, Counter())["calls"] += 1
            return self.fake(step, prompt)
        label = f"{self.label}/{step}/{uuid.uuid4().hex[:8]}"   # one counter per call: calls run side by side
        with lm.counting(label) as counts:
            before = Counter(counts)
            model = lm.make_lm(self.model)
            got = model(messages=[{"role": "user", "content": prompt}], attempt=attempt)
            after = Counter(counts)
        raw = got[0] if isinstance(got, list) else got
        raw = raw if isinstance(raw, str) else str(raw.get("text", raw)) if isinstance(raw, dict) else str(raw)
        with self._lock:
            self.steps.setdefault(step, Counter()).update(after - before)
        return raw

    def totals(self) -> dict[str, Any]:
        total: Counter = Counter()
        for c in self.steps.values():
            total.update(c)
        return {"steps": {k: dict(v) for k, v in self.steps.items()}, "total": dict(total),
                "model_seconds": {k: round(v, 1) for k, v in self.seconds.items()}}
