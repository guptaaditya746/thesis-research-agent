"""Fresh questions for the evidence-bundle experiment, and their gold derived by code from facts.jsonl.

    python experiments/evidence-bundles/questions.py      # writes runs/evidence-exp/questions.jsonl and gold.json

questions.jsonl holds only {qid, question}: this is all the answering workflows see.
gold.json is read only by score.py, after every run has finished.

Gold rule ("gold by code"): each question has a filter over facts.jsonl (kind result, about, dataset, measure,
setting). The gold is computed from the facts that pass the filter. No gold is typed by hand except the notes.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FACTS = REPO / "data/seed/webis/facts.jsonl"
NAMES = REPO / "services/paper-factory/runs/webis-haiku-v2/evqa-scores/fix4/gold.json"
OUT = REPO / "runs/evidence-exp"

QUESTIONS = [
    # e1 lookup: the tuned HarborQA cell of P15; near misses: P15 default 0.413, P16 0.406 (depth 100, as published),
    # P16 related-work sentence 0.413.
    {"qid": "e1", "type": "lookup",
     "question": "Once its hyperparameters are tuned, what nDCG@10 does LanternDense obtain on HarborQA?",
     "filter": {"about": "lanterndense", "dataset": "harborqa", "measure": "ndcg_at_10",
                "setting": {"tuning": "tuned"}}},
    # e2 effect with arithmetic: P1 Table 4 (P@10), 1000 vs 50000 training queries. Near miss: Table 2 (nDCG@10).
    {"qid": "e2", "type": "effect",
     "question": "Going from 1,000 to 50,000 training queries, by how much does QuillRank's P@10 on HarborQA rise "
                 "or fall?",
     "filter": {"about": "quillrank", "dataset": "harborqa", "measure": "p_at_10",
                "setting_in": {"training_queries": [1000, 50000]}},
     "order": ["training_queries", 1000, 50000]},
    # e3 best of two: P15 default HarborQA column. Near miss: P16 LanternDense 0.406 (depth 100, no tuning stated).
    {"qid": "e3", "type": "best",
     "question": "With default settings, which scores higher in nDCG@10 on HarborQA: QuillDense or LanternDense?",
     "filter": {"about_in": ["quilldense", "lanterndense"], "dataset": "harborqa", "measure": "ndcg_at_10",
                "setting": {"tuning": "default"}}},
    # e4 list: every system with an nDCG@10 value on FenwickNews (P1 Table 2, P15 Table 2). Near miss: ForgeT5's
    # FenwickNews value in P1 is MRR@10 only (it does have nDCG@10 in P15); QuillDense is said to be "evaluated on
    # both" in P15's prose but has no FenwickNews value.
    {"qid": "e4", "type": "list",
     "question": "Name every system for which an nDCG@10 result on FenwickNews is reported.",
     "filter": {"dataset": "fenwicknews", "measure": "ndcg_at_10"}},
    # e5 absent setting: P19 reports Marlow-run2 (0.562) but never names a phase; P20 has a pilot phase, but for
    # another team's run (marlow-bestrun-1, 0.549).
    {"qid": "e5", "type": "absent",
     "question": "During the pilot phase of the ArgSift-2026 campaign, how did Marlow-run2 score in nDCG@10?",
     "filter": {"about": "marlow_run2", "dataset": "argsift_2026", "measure": "ndcg_at_10",
                "setting": {"phase": "pilot"}},
     "closest": {"about_in": ["marlow_run2", "marlow_bestrun_1"], "dataset": "argsift_2026",
                 "measure": "ndcg_at_10"}},
]


def facts() -> list[dict]:
    return [json.loads(line) for line in FACTS.read_text(encoding="utf-8").splitlines() if line.strip()]


def subject(f: dict) -> str:
    return next(iter((f.get("about") or {}).values()), "")


def passes(f: dict, flt: dict) -> bool:
    if f.get("kind") != "result":
        return False
    if "about" in flt and subject(f) != flt["about"]:
        return False
    if "about_in" in flt and subject(f) not in flt["about_in"]:
        return False
    for k in ("dataset", "measure"):
        if k in flt and f.get(k) != flt[k]:
            return False
    for k, v in (flt.get("setting") or {}).items():
        if (f.get("setting") or {}).get(k) != v:
            return False
    for k, vs in (flt.get("setting_in") or {}).items():
        if (f.get("setting") or {}).get(k) not in vs:
            return False
    return True


def gold_of(q: dict, all_facts: list[dict], names: dict[str, str]) -> dict:
    hits = [f for f in all_facts if passes(f, q["filter"])]
    show = lambda key: names.get(key, key)   # noqa: E731
    rows = [{"fact": f["id"], "paper": f["paper"], "subject": show(subject(f)), "value": str(f["value"]),
             "setting": f.get("setting") or {}} for f in hits]
    g: dict = {"qid": q["qid"], "type": q["type"], "facts": [r["fact"] for r in rows], "rows": rows,
               "derived_by": "code (questions.py filter over data/seed/webis/facts.jsonl)", "filter": q["filter"]}
    if q["type"] == "lookup":
        vals = sorted({r["value"] for r in rows})
        g["answer"] = vals[0] if len(vals) == 1 else vals
    elif q["type"] == "effect":
        key, a, b = q["order"]
        va = next(Decimal(r["value"]) for r in rows if r["setting"].get(key) == a)
        vb = next(Decimal(r["value"]) for r in rows if r["setting"].get(key) == b)
        g["answer"] = {"from": str(va), "to": str(vb), "change": str(vb - va),
                       "direction": "fall" if vb < va else "rise" if vb > va else "none"}
    elif q["type"] == "best":
        top = max(rows, key=lambda r: Decimal(r["value"]))
        g["answer"] = {"winner": top["subject"], "values": {r["subject"]: r["value"] for r in rows}}
    elif q["type"] == "list":
        g["answer"] = sorted({r["subject"] for r in rows})
    elif q["type"] == "absent":
        g["answer"] = "not reported" if not rows else [r["value"] for r in rows]
        near = [f for f in all_facts if passes(f, q["closest"])]
        g["closest"] = [{"fact": f["id"], "paper": f["paper"], "subject": show(subject(f)), "value": str(f["value"]),
                         "setting": f.get("setting") or {}} for f in near]
    return g


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    names = json.loads(NAMES.read_text(encoding="utf-8"))["names"]
    all_facts = facts()
    with (OUT / "questions.jsonl").open("w", encoding="utf-8") as fh:
        for q in QUESTIONS:
            fh.write(json.dumps({"qid": q["qid"], "question": q["question"]}) + "\n")
    gold = {q["qid"]: gold_of(q, all_facts, names) for q in QUESTIONS}
    (OUT / "gold").mkdir(exist_ok=True)
    (OUT / "gold" / "gold.json").write_text(json.dumps(gold, indent=2) + "\n", encoding="utf-8")
    for g in gold.values():
        print(g["qid"], g["facts"], json.dumps(g["answer"]))


if __name__ == "__main__":
    main()
