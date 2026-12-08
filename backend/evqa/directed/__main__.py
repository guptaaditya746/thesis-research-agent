"""CLI of the directed prototype (opt-in; `evqa run` is untouched).

    uv run python -m evqa.directed --variant agent|fixed|both [--qids p01 ...] [--questions-file Q.jsonl]
        [--seed p02=replay.json] [--budget 14] [--workers 3] --out DIR

Questions: the domain's practice questions (pipeline view: qid and question only), or a JSONL file of {qid,
question}. Gold is never read here. Per run: DIR/<variant>/<qid>.json (checklist, answer, evidence record, trace,
calls, model counts, seconds) and DIR/summary.jsonl. --seed replays a recorded finding (JSON FindingDraft plus, per
condition, "text_in_question") as the first submit of both variants.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evqa import corpus as corpus_mod
from evqa import lm as lm_mod
from evqa.contracts import StepLLM
from evqa.directed.loop import answer_question
from evqa.directed.tools import Corpus


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m evqa.directed")
    ap.add_argument("--variant", choices=["agent", "fixed", "both"], default="both")
    ap.add_argument("--domain", default="webis")
    ap.add_argument("--split", default="practice")
    ap.add_argument("--qids", nargs="*", default=[])
    ap.add_argument("--questions-file", type=Path)
    ap.add_argument("--seed", action="append", default=[], help="QID=path to a recorded finding to replay first")
    ap.add_argument("--budget", type=int, default=14)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--backend", default="claude")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.questions_file:
        qs = [json.loads(x) for x in a.questions_file.read_text(encoding="utf-8").splitlines() if x.strip()]
        qs = [{"qid": q["qid"], "question": q["question"]} for q in qs]
    else:
        qs = [{"qid": q["qid"], "question": q["question"]} for q in corpus_mod.questions(a.domain, a.split)]
    if a.qids:
        qs = [q for q in qs if q["qid"] in a.qids]
    seeds = {}
    for s in a.seed:
        qid, path = s.split("=", 1)
        seeds[qid] = json.loads(Path(path).read_text(encoding="utf-8"))
    corpus = Corpus.load(a.domain)
    variants = ["fixed", "agent"] if a.variant == "both" else [a.variant]
    cfg = StepLLM(backend=a.backend, model=a.model, think=False)
    a.out.mkdir(parents=True, exist_ok=True)

    def one(job: tuple[str, dict]) -> dict:
        variant, q = job
        label = f"directed/{variant}/{q['qid']}"
        with lm_mod.counting(label) as counts:
            res = answer_question(q, variant, corpus, lm_mod.make_lm(cfg), a.budget,
                                  seed=json.loads(json.dumps(seeds[q["qid"]])) if q["qid"] in seeds else None)
        res["model_counts"] = dict(counts)
        res["replay_seed"] = q["qid"] in seeds
        d = a.out / variant
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{q['qid']}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        line = {k: res[k] for k in ("qid", "variant", "calls", "seconds", "stopped", "replay_seed", "model_counts")}
        line.update(status=res["answer"].get("status"), sentence=res["answer"].get("sentence"))
        print(json.dumps(line, ensure_ascii=False), flush=True)
        return line

    with ThreadPoolExecutor(a.workers) as pool:
        lines = list(pool.map(one, [(v, q) for q in qs for v in variants]))
    (a.out / "summary.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines),
                                          encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
