"""evqa arm of the evidence-bundle experiment. Run from backend/ with EVQA_LM_CACHE set to runs/evidence-exp/.

    EVQA_LM_CACHE=$REPO/runs/evidence-exp/llm-cache.jsonl uv run python ../experiments/evidence-bundles/run_evqa.py prep
    ... run_evqa.py answer            # both evidence conditions, every question

prep: per question, evqa's own Spec step and Find step, for real (evqa.spec.run, evqa.find.find). Saves
  runs/evidence-exp/evqa/<qid>/shared/{spec.json, find.jsonl, find_full.json, prep.json}. The spec is shared by
  both evidence conditions.
answer: per question and condition (retrieved = Find's hits, curated = bundles.py), a folder
  runs/evidence-exp/evqa/<qid>/<condition>/ is filled with spec.json and find.jsonl, then evqa.run.run_question runs
  the later steps itself (it skips a step whose file exists): columns, extract (with cell check and verifier),
  prune, link, answer. No evqa code is changed or copied. Counts per step come from evqa's own events.jsonl.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = REPO / "runs" / "evidence-exp"
assert os.environ.get("EVQA_LM_CACHE") == str(OUT / "llm-cache.jsonl"), "set EVQA_LM_CACHE to runs/evidence-exp"
sys.path.insert(0, str(HERE))

from evqa import lm  # noqa: E402
from evqa.contracts import FindHit, RunConfig, read_jsonl  # noqa: E402
from evqa.run import Events, run_question  # noqa: E402

CFG = RunConfig.model_validate({
    "name": "evidence-exp", "domain": "webis", "mode": "benchmark", "split": "practice", "questions": [],
    "llm": {"backend": "claude", "model": "claude-haiku-5-5", "think": False}, "steps": {},
    "find": {"search_terms": True, "screen_max_papers": 20, "agent_max_steps": 6, "agent": True},
    "closed_book": False})


def questions() -> list[dict]:
    return [json.loads(line) for line in (OUT / "questions.jsonl").read_text().splitlines() if line.strip()]


def prep_one(q: dict) -> None:
    from evqa import spec as spec_step
    from evqa.find import find
    d = OUT / "evqa" / q["qid"] / "shared"
    d.mkdir(parents=True, exist_ok=True)
    info: dict = {}
    if not (d / "spec.json").is_file():
        t0 = time.monotonic()
        with lm.counting(f"{q['qid']}/spec") as c:
            s = spec_step.run({"qid": q["qid"], "question": q["question"], "intent_card": []}, CFG)
        info["spec"] = {"seconds": round(time.monotonic() - t0, 1), "llm": dict(c)}
        (d / "spec.json").write_text(s.model_dump_json(indent=2) + "\n")
    from evqa.contracts import Spec
    s = Spec.model_validate_json((d / "spec.json").read_text())
    if not (d / "find.jsonl").is_file():
        t0 = time.monotonic()
        with lm.counting(f"{q['qid']}/find") as c:
            res = find(s, "webis", CFG)
        info["find"] = {"seconds": round(time.monotonic() - t0, 1), "llm": dict(c)}
        (d / "find_full.json").write_text(res.model_dump_json(indent=2) + "\n")
        (d / "find.jsonl").write_text("".join(h.model_dump_json() + "\n" for h in res.hits))
    if info:
        old = json.loads((d / "prep.json").read_text()) if (d / "prep.json").is_file() else {}
        (d / "prep.json").write_text(json.dumps({**old, **info}, indent=2) + "\n")
    print(q["qid"], "prep done", json.dumps(info), flush=True)


def answer_one(q: dict, condition: str) -> dict:
    from bundles import curated_hits
    shared = OUT / "evqa" / q["qid"] / "shared"
    d = OUT / "evqa" / q["qid"] / condition
    if (d / "answer.json").is_file():
        print(q["qid"], condition, "already done", flush=True)
        return {}
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(shared / "spec.json", d / "spec.json")
    if condition == "retrieved":
        shutil.copy(shared / "find.jsonl", d / "find.jsonl")
    else:
        hits = curated_hits(q["qid"])
        (d / "find.jsonl").write_text("".join(h.model_dump_json() + "\n" for h in hits))
    t0 = time.monotonic()
    ok = run_question({"qid": q["qid"], "question": q["question"]}, CFG, d, Events(d / "events.jsonl"))
    out = {"qid": q["qid"], "condition": condition, "ok": ok, "seconds": round(time.monotonic() - t0, 1)}
    (d / "wall.json").write_text(json.dumps(out) + "\n")
    print(json.dumps(out), flush=True)
    return out


def main() -> None:
    what = sys.argv[1]
    only = sys.argv[2:] or None
    qs = [q for q in questions() if only is None or q["qid"] in only]
    if what == "prep":
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(prep_one, qs))
    elif what == "answer":
        for q in qs:            # one at a time, so each run's latency is its own
            for cond in ("retrieved", "curated"):
                answer_one(q, cond)


if __name__ == "__main__":
    main()
