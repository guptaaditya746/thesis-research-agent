"""Run the evidence compiler prototype on questions (opt-in; `evqa run` is unchanged).

    cd backend
    EVQA_LM_CACHE=$PWD/../runs/compiler/llm-cache.jsonl uv run python -m evqa.compiler \
        --questions-file ../runs/compiler/questions.jsonl --out ../runs/compiler/try [--qids f01 f02]

The questions file holds {qid, question} per line; without it the practice questions of the domain are used. Per
question the output folder gets <qid>.json (spec, status, sentence, records, obligations, scope, steps, cost).
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evqa import corpus
from evqa.compiler import locate, source
from evqa.compiler.calls import Meter
from evqa.compiler.pipeline import answer_question


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", default="webis")
    ap.add_argument("--questions-file", type=Path)
    ap.add_argument("--qids", nargs="*")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--parallel", type=int, default=2)
    a = ap.parse_args()
    if a.questions_file:
        qs = [json.loads(line) for line in a.questions_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        qs = corpus.questions(a.domain, "practice")
    qs = [q for q in qs if not a.qids or q["qid"] in a.qids]
    index = locate.Index(source.read_corpus(corpus.papers(a.domain)))
    a.out.mkdir(parents=True, exist_ok=True)

    def one(q: dict) -> None:
        path = a.out / f"{q['qid']}.json"
        if path.is_file():
            print(q["qid"], "already done", flush=True)
            return
        out = answer_question(q["qid"], q["question"], index, Meter(q["qid"]))
        path.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        print(q["qid"], out["status"], "|", out["sentence"][:300], "|", json.dumps(out["cost"]["total"]),
              f"{out['seconds']}s", flush=True)

    with ThreadPoolExecutor(a.parallel) as pool:
        list(pool.map(one, qs))


if __name__ == "__main__":
    main()
