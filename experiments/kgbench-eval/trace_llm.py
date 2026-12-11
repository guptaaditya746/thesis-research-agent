"""Traceability score with a blind Haiku reader (cite-check-v1): does each cited statement follow from what it cites?

Same units as trace_score.py (System N: each claim with its exact evidence spans; PaperQA2: each answer sentence
with all kept contexts of the paper(s) its marker names, the next marker in the paragraph covering uncited
sentences). One call per cited statement sees only the statement and the cited passages, each under its paper's
title: no system names, question, gold or paper ids. Code checks the output; a failed check gets one repair call.
Calls are cached and logged by evqa.llm (a rerun costs nothing). Reason for this check: the NLI check (trace-v1)
missed 8 of 10 hand-checked N citations (study named by description, values in a table row, claim spread over
two sentences).

usage (repo .venv, from backend/):
  python ../experiments/kgbench-eval/trace_llm.py DOCS_DIR OUT.json [--sample K --seed S] [--workers W] \
      N:<name>=<answers_dir> ... PQA:<name>=<answers_dir> ...
"""
import argparse, hashlib, json, random, re, sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "backend"), str(Path(__file__).parent)]
from evqa import llm  # noqa: E402
import trace_score  # noqa: E402

MODEL = "claude-haiku-5-5"
VERSION = "cite-check-v1"
MAX_CHARS = 120000

SYSTEM = """Task: decide whether the cited passages support one statement taken from an answer about research papers.

Input:
- statement: one statement from the answer.
- passages: the text the statement cites, each with the title of the paper it comes from.

Output fields:
- verdict: "full" when the passages state everything the statement says; "partial" when they state only some of it, or state it more weakly or with fewer conditions; "no" when they do not state it, contradict it, or state it about a different study.
- missing: the part of the statement the passages do not state, at most 20 words ("" for full).

Rules:
- A statement may name a study by a description ("the field study", "the user survey"). Accept the description when the paper's title or the passage fits it; the exact words are not needed.
- Read tables: a table's caption, column headers and row label state the meaning of each value in that row.
- Judge all passages together: a statement may combine several of them.
- A conclusion, explanation or recommendation counts only when the passages state it; reasoning they do not state is "partial" or "no".
- Numbers, units, conditions and directions (more or less, both ways or one way) must all match.
- Judge only what the passages say, not what you know.

Example 1.
statement: In the loan records study, branch libraries lent 52 % of their e-books within a month, against 30 % for the central library.
passages:
[1] ("E-Book Lending Across a City Library System") **Table 1.** E-books lent within one month (%) by library. | Library | share | |---|---| | central library | 30 | | branch libraries | 52 |
output: {"verdict":"full","missing":""}

Example 2.
statement: The laboratory study of spoken queries reports that the error rate fell after the update.
passages:
[1] ("A Laboratory Test of Spoken Queries") After the update, the word error rate fell from 12 % to 8 % on the test set.
output: {"verdict":"full","missing":""}

Example 3.
statement: The editor survey found that editors prefer short abstracts, and it covered three countries.
passages:
[1] ("What Editors Want from Abstracts") Most responding editors preferred short abstracts to long ones.
output: {"verdict":"partial","missing":"That the survey covered three countries."}

Example 4.
statement: The replication found the same effect as the original study.
passages:
[1] ("Replicating the Anchoring Effect in Search") In our replication the effect did not appear: ratings were the same in both conditions.
output: {"verdict":"no","missing":"The passage says the replication did not find the effect."}"""

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["verdict", "missing"],
          "properties": {"verdict": {"type": "string", "enum": ["full", "partial", "no"]},
                         "missing": {"type": "string"}}}
REPAIR = ("\n\nYour previous output for this input failed these checks:\n{fails}\n\nPrevious output:\n{prev}\n\n"
          "Return a corrected output for the same input.")


def check(out):
    fails = []
    if out.get("verdict") not in ("full", "partial", "no"):
        fails.append("verdict must be full, partial or no")
    if out.get("verdict") == "full" and out.get("missing", "").strip():
        fails.append('missing must be "" when the verdict is full')
    if out.get("verdict") in ("partial", "no") and not out.get("missing", "").strip():
        fails.append("missing must say what is not stated when the verdict is partial or no")
    if len(out.get("missing", "").split()) > 25:
        fails.append("missing must be at most 20 words")
    return fails


def ask(lm, user):
    prompt = user
    for _ in range(2):
        try:
            out = llm.call(lm, SYSTEM, prompt, SCHEMA, step=VERSION)
        except llm.LLMError:
            continue
        fails = check(out)
        if not fails:
            return out
        prompt = user + REPAIR.format(fails="\n".join(f"- {f}" for f in fails), prev=json.dumps(out))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docs", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("systems", nargs="+")
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=20)
    a = ap.parse_args()
    docs = {p.parent.name: p.read_text(encoding="utf-8") for p in a.docs.glob("*/paper.md")}
    title = {d: (re.search(r"^# (.+)$", t, re.M).group(1).strip() if re.search(r"^# (.+)$", t, re.M) else "untitled")
             for d, t in docs.items()}
    alias = {d.replace("_", "").lower(): d for d in docs}
    lm = llm.ClaudeCode(MODEL)
    result = {"version": VERSION, "model": MODEL, "prompt_sha256": hashlib.sha256((SYSTEM + json.dumps(SCHEMA)).encode()).hexdigest(),
              "sample": a.sample, "seed": a.seed, "systems": {}}
    for arg in a.systems:
        kind, rest = arg.split(":", 1)
        name, folder = rest.split("=", 1)
        items = []
        for p in sorted(Path(folder).glob("H*_Q??.json")):
            qid, sts = trace_score.n_statements(p, docs, {"spans": 0, "exact": 0}) if kind == "N" else trace_score.pqa_statements(p)
            items += [(qid, i, s) for i, s in enumerate(sts)]
        if a.sample:
            items = random.Random(a.seed).sample(items, min(a.sample, len(items)))

        def one(it):
            qid, i, s = it
            rec = {"qid": qid, "i": i, "type": s["type"], "text": s["text"], "cited_chars": s["cited_chars"]}
            if not s["cited"] or not s["cites"]:
                return {**rec, "verdict": "uncited", "missing": None, "truncated": False}
            body, used = [], 0
            for n, (doc, text) in enumerate(s["cites"], 1):
                d = alias.get(doc.lower().replace("_", ""), doc)
                text = text[:max(0, MAX_CHARS - used)]
                used += len(text)
                if text:
                    body.append(f'[{n}] ("{title.get(d, "untitled")}") {" ".join(text.split())}')
            user = f"statement: {s['text']}\npassages:\n" + "\n".join(body)
            out = ask(lm, user)
            return {**rec, "verdict": out["verdict"] if out else "failed", "missing": out["missing"] if out else None,
                    "truncated": used >= MAX_CHARS}

        recs = llm.pmap(one, items, workers=a.workers)
        v = Counter(r["verdict"] for r in recs)
        cited = [r for r in recs if r["verdict"] != "uncited"]
        by_type = {}
        for r in cited:
            by_type.setdefault(r["type"], Counter())[r["verdict"]] += 1
        summary = {"statements": len(recs), "verdicts": dict(v),
                   "full_share_of_cited": round(v["full"] / len(cited), 3) if cited else None,
                   "full_or_partial_share_of_cited": round((v["full"] + v["partial"]) / len(cited), 3) if cited else None,
                   "full_share_of_all": round(v["full"] / len(recs), 3) if recs else None,
                   "by_type": {k: dict(c) for k, c in by_type.items()},
                   "truncated": sum(r["truncated"] for r in recs)}
        result["systems"][name] = {"kind": kind, "folder": folder, "summary": summary, "statements": recs}
        print(name, json.dumps(summary), flush=True)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
