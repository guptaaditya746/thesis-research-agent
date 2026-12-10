"""Run the research agent on a question file.

    cd backend && EVQA_LM_CACHE=<file> EVQA_MAX_CALLS=8 uv run python -m evqa.research \
        --domain webis100 --questions-file Q.jsonl --out DIR [--mode execute|free] [--turns 8] [--qids a,b] [--parallel 4]

Writes DIR/<qid>.json (answer, checks, the whole trace, cost) and DIR/summary.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evqa.compiler.calls import Meter
from evqa.paths import DATASET
from evqa.research.agent import Limits, investigate
from evqa.research.index import Index
from evqa.research.structure import check, read_paper


def load(domain: str) -> dict:
    root = DATASET / domain
    files = sorted(root.glob("*/paper.md"), key=lambda p: (len(p.parent.name), p.parent.name))
    docs = {f.parent.name: read_paper(f.parent.name, f.read_text(encoding="utf-8")) for f in files}
    bad = {p: check(d) for p, d in docs.items() if check(d)}
    if bad:                                   # a part that does not point at its own text is a reader bug: stop
        raise SystemExit(f"structure check failed: {dict(list(bad.items())[:3])}")
    return docs


def main() -> int:
    ap = argparse.ArgumentParser(prog="evqa.research")
    ap.add_argument("--domain", default="webis100")
    ap.add_argument("--questions-file", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", default="execute", choices=["execute", "free"])
    ap.add_argument("--turns", type=int, default=8)
    ap.add_argument("--qids", default="")
    ap.add_argument("--parallel", type=int, default=4)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    docs = load(a.domain)
    index = Index(docs)
    qs = [json.loads(x) for x in Path(a.questions_file).read_text(encoding="utf-8").splitlines() if x.strip()]
    if a.qids:
        qs = [q for q in qs if q["qid"] in a.qids.split(",")]

    def one(q: dict) -> dict:
        dest = out / f"{q['qid']}.json"
        if dest.exists():
            done = json.loads(dest.read_text(encoding="utf-8"))
            if done.get("status") != "error":            # a crashed question is run again, never reused
                return done
        meter = Meter(f"research/{q['qid']}")
        try:
            r = investigate(q["qid"], q["question"], docs, meter, index=index, limits=Limits(turns=a.turns), mode=a.mode)
        except Exception as e:  # noqa: BLE001 - one question must not stop the run; the failure is recorded
            r = {"qid": q["qid"], "question": q["question"], "status": "error", "sentence": f"{type(e).__name__}: {e}",
                 "values": [], "names": [], "evidence": [], "turns": 0, "cost": meter.totals(), "seconds": 0}
        dest.write_text(json.dumps(r, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        print(f"done {q['qid']} {r['status']} turns={r['turns']} :: {r['sentence'][:150]}", flush=True)
        return r

    with ThreadPoolExecutor(max_workers=a.parallel) as pool:
        rs = list(pool.map(one, qs))
    (out / "summary.json").write_text(json.dumps([{k: r.get(k) for k in ("qid", "status", "sentence", "values", "names", "turns", "seconds")} for r in rs],
                                                 ensure_ascii=False, indent=1), encoding="utf-8")
    print("done all", len(rs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
