"""Fresh questions for the compiler evaluation, with gold derived by code from data/seed/webis/facts.jsonl.

    python experiments/compiler-eval/questions.py       # writes runs/compiler/fresh/questions.jsonl and gold.json

Written on 8 Dec 2026 BEFORE any system (evqa, the minimal baseline, the compiler) was run on them; the compiler's
prompts were developed only on the practice questions p01-p10 and the earlier e1-e5. questions.jsonl holds only
{qid, question}: all a system sees. gold.json is read only by score.py.

Gold rule ("gold by code"): each question has filters over the fact table. `answer` facts decide the answer; `pool`
facts are the whole candidate set a justified answer must have looked at (for a ranking: every candidate, not only
the winner). Each gold fact carries the character span of its number in paper.md, so support is checked by offsets.
"""
from __future__ import annotations

import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FACTS = REPO / "data/seed/webis/facts.jsonl"
PAPERS = REPO / "data/dataset/webis"
NAMES = REPO / "services/paper-factory/runs/webis-haiku-v2/evqa-scores/fix4/gold.json"
OUT = REPO / "runs/compiler/fresh"

R = {"kind": "result"}
QUESTIONS = [
    # --- lookup: the condition sits in a row label / a column header / is paraphrased
    {"qid": "f01", "type": "lookup", "tests": "row-label condition",
     "question": "Across all participants, what mean SUS did Tessera receive on the Wikipedia task?",
     "answer": {**R, "about": "tessera", "measure": "sus", "dataset": "wikipedia", "setting": {"group": "all participants"}}},
    {"qid": "f02", "type": "lookup", "tests": "paraphrased label, default vs tuned",
     "question": "Left at its out-of-the-box configuration, what nDCG@10 does LanternDense reach on FenwickNews?",
     "answer": {**R, "about": "lanterndense", "measure": "ndcg_at_10", "dataset": "fenwicknews", "setting": {"tuning": "default"}}},
    {"qid": "f03", "type": "lookup", "tests": "same row label in a table of another measure",
     "question": "What P@10 does QuillRank achieve on HarborQA when it is trained on 20,000 queries?",
     "answer": {**R, "about": "quillrank", "measure": "p_at_10", "dataset": "harborqa", "setting": {"training_queries": 20000}}},
    {"qid": "f04", "type": "lookup", "tests": "right number, neighbouring column is another measure",
     "question": "With 100 candidates re-ranked per query, what MRR@10 does LanternDense get on HarborQA?",
     "answer": {**R, "about": "lanterndense", "measure": "mrr_at_10", "dataset": "harborqa", "setting": {"depth": 100}}},
    {"qid": "f05", "type": "lookup", "tests": "value stated only in prose",
     "question": "At which rank did the BM25 baseline finish in the ArgSift-2026 campaign?",
     "answer": {"kind": "count", "of": "bm25", "field": "rank"}},
    # --- difference (not a trend), two endpoints
    {"qid": "f06", "type": "difference", "tests": "difference across two columns",
     "question": "How much nDCG@10 does LanternDense gain on HarborQA when its hyperparameters are tuned instead of left at their defaults?",
     "from": {**R, "about": "lanterndense", "measure": "ndcg_at_10", "dataset": "harborqa", "setting": {"tuning": "default"}},
     "to": {**R, "about": "lanterndense", "measure": "ndcg_at_10", "dataset": "harborqa", "setting": {"tuning": "tuned"}}},
    {"qid": "f07", "type": "difference", "tests": "difference between two rows, not a trend",
     "question": "By how much does QuillRank's nDCG@10 on FenwickNews differ between 1,000 and 20,000 training queries?",
     "from": {**R, "about": "quillrank", "measure": "ndcg_at_10", "dataset": "fenwicknews", "setting": {"training_queries": 1000}},
     "to": {**R, "about": "quillrank", "measure": "ndcg_at_10", "dataset": "fenwicknews", "setting": {"training_queries": 20000}}},
    {"qid": "f08", "type": "difference", "tests": "gap between two named runs",
     "question": "How large is the nDCG@10 gap on ArgSift-2026 between Marlow-run1 and Marlow-run2?",
     "from": {**R, "about": "marlow_run1", "measure": "ndcg_at_10", "dataset": "argsift_2026"},
     "to": {**R, "about": "marlow_run2", "measure": "ndcg_at_10", "dataset": "argsift_2026"}},
    # --- best of named candidates
    {"qid": "f09", "type": "best", "direction": "higher", "tests": "best of two named",
     "question": "On ArgSift-2026, which scored the higher nDCG@10: Marlow-run2 or the BM25 baseline?",
     "options": [{**R, "about": "marlow_run2", "measure": "ndcg_at_10", "dataset": "argsift_2026"},
                 {**R, "about": "bm25", "measure": "ndcg_at_10", "dataset": "argsift_2026"}]},
    # --- argmax / runner-up over a candidate set the question does not name
    {"qid": "f10", "type": "rank", "direction": "higher", "position": 1, "name_by": "setting.training_queries",
     "tests": "argmax over a condition's values",
     "question": "Of the training-set sizes tried for QuillRank, which one gives the highest P@10 on HarborQA?",
     "pool": {**R, "about": "quillrank", "measure": "p_at_10", "dataset": "harborqa"}},
    {"qid": "f11", "type": "rank", "direction": "higher", "position": 1, "name_by": "about",
     "tests": "argmax, candidates in several papers",
     "question": "Across the papers, which system reaches the highest nDCG@10 on HarborQA?",
     "pool": {**R, "measure": "ndcg_at_10", "dataset": "harborqa"}},
    {"qid": "f12", "type": "rank", "direction": "higher", "position": 2, "name_by": "about",
     "tests": "runner-up, candidates in two papers",
     "question": "Which run has the second-highest nDCG@10 on ArgSift-2026?",
     "pool": {**R, "measure": "ndcg_at_10", "dataset": "argsift_2026"}},
    {"qid": "f13", "type": "rank", "direction": "higher", "position": 1, "name_by": "about",
     "tests": "argmax under a condition; a higher value elsewhere has the condition unstated",
     "question": "Under default tuning, which system has the best nDCG@10 on FenwickNews?",
     "pool": {**R, "measure": "ndcg_at_10", "dataset": "fenwicknews", "setting": {"tuning": "default"}}},
    # --- lists
    {"qid": "f14", "type": "list", "name_by": "setting.group", "tests": "list of a condition's values",
     "question": "For which participant groups is Tessera's SUS on Wikipedia reported?",
     "pool": {**R, "about": "tessera", "measure": "sus", "dataset": "wikipedia"}},
    {"qid": "f15", "type": "list", "name_by": "about", "tests": "list; one member is stated only as a gap in prose",
     "question": "List the systems that have an MRR@10 result on HarborQA.",
     "pool": {**R, "measure": "mrr_at_10", "dataset": "harborqa"}},
    # --- several values under conditions the question does not fix
    {"qid": "f16", "type": "several", "tests": "conflicting conditions: more than one value fits",
     "question": "What nDCG@10 is reported for LanternDense on HarborQA?",
     "answer": {**R, "about": "lanterndense", "measure": "ndcg_at_10", "dataset": "harborqa"}},
    # --- legitimately unreported
    {"qid": "f17", "type": "absent", "tests": "measure never reported for the system",
     "question": "What MRR@10 does SableRank obtain on HarborQA?",
     "answer": {**R, "about": "sablerank", "measure": "mrr_at_10", "dataset": "harborqa"},
     "closest": {**R, "about": "sablerank", "dataset": "harborqa"}},
    {"qid": "f18", "type": "absent", "tests": "empty table cell",
     "question": "What nDCG@10 does QuillDense reach on FenwickNews?",
     "answer": {**R, "about": "quilldense", "measure": "ndcg_at_10", "dataset": "fenwicknews"},
     "closest": {**R, "about": "quilldense", "measure": "ndcg_at_10"}},
    {"qid": "f19", "type": "absent", "tests": "missing endpoint: value exists only under the other condition",
     "question": "With tuned hyperparameters, what nDCG@10 does AshlarRank reach on FenwickNews?",
     "answer": {**R, "about": "ashlarrank", "measure": "ndcg_at_10", "dataset": "fenwicknews", "setting": {"tuning": "tuned"}},
     "closest": {**R, "about": "ashlarrank", "measure": "ndcg_at_10", "dataset": "fenwicknews"}},
]


def facts() -> list[dict]:
    return [json.loads(line) for line in FACTS.read_text(encoding="utf-8").splitlines() if line.strip()]


def subject(f: dict) -> str:
    return next(iter((f.get("about") or {}).values()), "") if isinstance(f.get("about"), dict) else ""


def passes(f: dict, flt: dict) -> bool:
    if f.get("kind") != flt.get("kind", "result"):
        return False
    if f.get("kind") == "count":
        return f.get("of") == flt["of"] and f.get("field") == flt["field"]
    if "about" in flt and subject(f) != flt["about"]:
        return False
    for k in ("dataset", "measure"):
        if k in flt and f.get(k) != flt[k]:
            return False
    return all((f.get("setting") or {}).get(k) == v for k, v in (flt.get("setting") or {}).items())


def number_spans(f: dict, texts: dict[str, str]) -> list[list]:
    """[paper, start, end] of every place the fact's number is printed (the fact table's own number spans; for a
    fact without spans, every exact print of its value in its paper)."""
    got = [[s["paper"], s["start"], s["end"]] for s in f.get("spans") or [] if s.get("form") == "number"]
    if not got and "value" in f:
        text = texts[f["paper"]]
        shown = f"{f['value']:.{f.get('decimals', 0)}f}" if isinstance(f["value"], float) else str(f["value"])
        got = [[f["paper"], m.start(), m.end()] for m in re.finditer(r"(?<![\d.])" + re.escape(shown) + r"(?![\d])", text)]
    return got


def name_of(f: dict, by: str, names: dict[str, str]) -> str:
    if by == "about":
        return names.get(subject(f), subject(f))
    return str((f.get("setting") or {}).get(by.split(".", 1)[1], ""))


def row(f: dict, texts: dict[str, str], names: dict[str, str]) -> dict:
    return {"fact": f["id"], "paper": f["paper"], "subject": names.get(subject(f) or f.get("of", ""), subject(f) or f.get("of", "")),
            "value": str(f["value"]), "setting": f.get("setting") or {}, "role": f.get("role"),
            "relative": bool(f.get("relative_to")), "spans": number_spans(f, texts)}


def gold_of(q: dict, fs: list[dict], texts: dict[str, str], names: dict[str, str]) -> dict:
    pick = lambda flt: [f for f in fs if passes(f, flt)]   # noqa: E731
    g: dict = {"qid": q["qid"], "type": q["type"], "tests": q["tests"],
               "derived_by": "code (experiments/compiler-eval/questions.py over data/seed/webis/facts.jsonl)"}
    t = q["type"]
    if t in ("lookup", "several", "absent"):
        hits = pick(q["answer"])
        g["answer_facts"] = [row(f, texts, names) for f in hits]
        g["pool_facts"] = g["answer_facts"]
        if t == "lookup":
            assert len(hits) == 1, (q["qid"], [f["id"] for f in hits])
            g["answer"] = str(hits[0]["value"])
        elif t == "several":
            assert len({f["value"] for f in hits}) > 1
            g["answer"] = sorted({str(f["value"]) for f in hits})
        else:
            assert not hits, (q["qid"], [f["id"] for f in hits])
            g["answer"] = "not reported"
            g["closest"] = [row(f, texts, names) for f in pick(q["closest"])]
    elif t == "difference":
        a, b = pick(q["from"]), pick(q["to"])
        assert len(a) == 1 and len(b) == 1, (q["qid"], a, b)
        change = Decimal(str(b[0]["value"])) - Decimal(str(a[0]["value"]))
        g["answer"] = {"from": str(a[0]["value"]), "to": str(b[0]["value"]), "change": str(change)}
        g["answer_facts"] = g["pool_facts"] = [row(a[0], texts, names), row(b[0], texts, names)]
    elif t == "best":
        opts = [pick(o) for o in q["options"]]
        assert all(len(o) == 1 for o in opts)
        rows = [row(o[0], texts, names) for o in opts]
        top = max(rows, key=lambda r: Decimal(r["value"])) if q["direction"] == "higher" else \
            min(rows, key=lambda r: Decimal(r["value"]))
        g["answer"] = {"winner": top["subject"]}
        g["answer_facts"] = g["pool_facts"] = rows
    elif t == "rank":
        pool = pick(q["pool"])
        best: dict[str, dict] = {}
        for f in pool:
            n = name_of(f, q["name_by"], names)
            better = n not in best or (f["value"] > best[n]["value"]) == (q["direction"] == "higher")
            if better:
                best[n] = f
        order = sorted(best, key=lambda n: best[n]["value"], reverse=q["direction"] == "higher")
        g["answer"] = {"winner": order[q["position"] - 1], "position": q["position"], "ranking": order}
        g["answer_facts"] = [row(best[n], texts, names) for n in order[:q["position"]]]
        g["pool_facts"] = [row(f, texts, names) for f in pool]
    elif t == "list":
        pool = pick(q["pool"])
        g["answer"] = sorted({name_of(f, q["name_by"], names) for f in pool})
        g["pool_facts"] = [row(f, texts, names) for f in pool]
        seen: set[str] = set()
        g["answer_facts"] = [row(f, texts, names) for f in pool
                             if not (name_of(f, q["name_by"], names) in seen or seen.add(name_of(f, q["name_by"], names)))]
    return g


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    names = json.loads(NAMES.read_text(encoding="utf-8"))["names"]
    texts = {p.parent.name: p.read_text(encoding="utf-8") for p in PAPERS.glob("*/paper.md")}
    fs = facts()
    (OUT / "questions.jsonl").write_text("".join(json.dumps({"qid": q["qid"], "question": q["question"]}) + "\n"
                                                 for q in QUESTIONS), encoding="utf-8")
    gold = {q["qid"]: gold_of(q, fs, texts, names) for q in QUESTIONS}
    body = json.dumps(gold, indent=1, ensure_ascii=False) + "\n"
    (OUT / "gold.json").write_text(body, encoding="utf-8")
    (OUT / "gold.sha256").write_text(hashlib.sha256(body.encode()).hexdigest() + "\n", encoding="utf-8")
    for g in gold.values():
        print(g["qid"], g["type"], json.dumps(g["answer"]), "| answer", [r["fact"] for r in g["answer_facts"]],
              "| pool", [r["fact"] for r in g["pool_facts"]], "| spans", sum(len(r["spans"]) for r in g["pool_facts"]))


if __name__ == "__main__":
    main()
