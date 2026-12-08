"""Wording check of the fresh questions: content-word Jaccard against the practice questions, and which content
words of each fresh question occur in evqa's prompt modules (directed/ is not read). Mirrors the idea of
backend/evqa/tests/test_prompt_examples.py (stemmed words, stop words removed), simplified.

    python experiments/evidence-bundles/wording.py
"""
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
STOP = {"a", "an", "the", "of", "on", "in", "at", "to", "as", "and", "or", "if", "it", "its", "is", "are", "was",
        "be", "by", "for", "with", "from", "than", "that", "this", "do", "does", "did", "have", "has", "what", "which",
        "how", "when", "who", "any", "each", "all", "not", "no", "per", "s", "once", "much", "every", "name", "go"}
PROMPTS = ["spec/prompts.py", "find/prompts.py", "extract/prompt.py", "extract/paper_columns.py", "extract/links.py"]


def stem(w):
    w = w.lower().removesuffix("'s")
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def words(t):
    return {stem(x) for x in re.findall(r"[A-Za-z][\w@\-]*", t)} - STOP


fresh = [json.loads(l) for l in (REPO / "runs/evidence-exp/questions.jsonl").read_text().splitlines()]
practice = [json.loads(l) for l in (REPO / "data/seed/webis/questions.jsonl").read_text().splitlines()]
prompt_words = set()
for m in PROMPTS:
    prompt_words |= words((REPO / "backend/evqa" / m).read_text())
for q in fresh:
    w = words(q["question"])
    best = max(practice, key=lambda p: len(w & words(p["question"])) / len(w | words(p["question"])))
    j = len(w & words(best["question"])) / len(w | words(best["question"]))
    print(f"{q['qid']}: max Jaccard {j:.2f} vs {best['id']}; content words also in prompts: "
          f"{sorted(w & prompt_words)}")
