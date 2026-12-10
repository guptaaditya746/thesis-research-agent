"""Validation step 1: candidate passages for each gold question, searched over the WHOLE corpus (all groups).

Two searches per question (BM25 over paragraphs, no model calls, no cost):
  blind      - the question text only (what a searcher without the gold could find);
  gold_aware - the question plus the gold's required points and qualifications.
Optionally a third source, system_cited: paragraphs that the evaluated systems cited (--systems, every system the
same way; the output does not say which system cited what). Results are pooled and deduplicated. Each candidate says whether it overlaps the question's gold evidence and
whether it comes from another generation group (a possible missing cross-group source). Nothing is decided here:
the output is input for the later interpretation and comparison steps.

usage (thesis-scorer env):  python candidates.py KGBENCH_DIR OUT.json [--groups H01 H02] [--k 10]
                                [--systems ANSWER_DIR ...] [--k-cited 6]
An ANSWER_DIR holds one <qid>.json per question: System N answers (evidence: document_id, start_char, end_char) or
PaperQA2 scorer inputs (contexts: paper, text).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

from thesis_scorer import kgbench

WORD = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)?")
STOP = set("a an and are as at be by for from has have in is it its of on or that the this to was were which with "
           "what how does do did their they than these those into not but also can between".split())


def tokens(text: str) -> list[str]:
    return [w for w in WORD.findall(text.lower()) if w not in STOP]


def paragraphs(pid: str, text: str) -> list[dict]:
    """Blank-line separated blocks with char offsets; headings-only blocks are skipped."""
    out = []
    for m in re.finditer(r"(?:[^\n]|\n(?!\s*\n))+", text):
        block = m.group(0).strip()
        if not block or re.fullmatch(r"#+ .*", block):
            continue
        out.append({"paper": pid, "start": m.start(), "end": m.end(), "text": m.group(0)})
    return out


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75) -> None:
        self.docs, self.k1, self.b = [Counter(d) for d in docs], k1, b
        self.lens = [len(d) for d in docs]
        self.avg = sum(self.lens) / len(docs)
        df = Counter(w for d in self.docs for w in d)
        n = len(docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def score(self, query: list[str], i: int) -> float:
        d = self.docs[i]
        return sum(self.idf[w] * d[w] * (self.k1 + 1) / (d[w] + self.k1 * (1 - self.b + self.b * self.lens[i] / self.avg))
                   for w in set(query) if w in d)

    def top(self, query: list[str], k: int, among: list[int] | None = None) -> list[tuple[int, float]]:
        scores = [(i, s) for i in (range(len(self.docs)) if among is None else among)
                  if (s := self.score(query, i)) > 0]
        return sorted(scores, key=lambda x: -x[1])[:k]


def cited_spans(dirs: list[Path], papers: dict[str, str]) -> dict[str, list[tuple[str, int, int]]]:
    """qid -> (paper, start, end) of every passage any system cited. A PaperQA2 context is located by its text."""
    spans: dict[str, list[tuple[str, int, int]]] = {}
    for d in dirs:
        for f in sorted(d.glob("H*_Q*.json")):
            if f.name.endswith(".record.json"):
                continue
            rec = json.loads(f.read_text())
            out = spans.setdefault(rec["qid"], [])
            for e in rec.get("evidence") or []:
                out.append((e["document_id"], e["start_char"], e["end_char"]))
            for c in rec.get("contexts") or []:
                text = c["text"].strip()
                at = papers.get(c["paper"], "").find(text)
                if text and at >= 0:
                    out.append((c["paper"], at, at + len(text)))
    return spans


def question_texts(kg: Path, collections: list[str]) -> dict[str, str]:
    texts = {}
    for name in collections:
        key = name.removeprefix("heldout_")
        for q in json.loads((kg / name / "public/questions.json").read_text()):
            texts[f"{key}_{q['id']}"] = q["question"]
    return texts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("kgbench", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--groups", nargs="*", help="only questions from these groups (search is always corpus-wide)")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--systems", nargs="*", type=Path, default=[], help="answer dirs of the evaluated systems")
    ap.add_argument("--k-cited", type=int, default=6, help="system-cited paragraphs kept per question")
    a = ap.parse_args()

    gold, evidence, papers, corpus = kgbench.load_global(a.kgbench)  # all groups: search is never group-limited
    texts = question_texts(a.kgbench, corpus["collections"])
    passages = [p for pid in sorted(papers) for p in paragraphs(pid, papers[pid])]
    index = BM25([tokens(p["text"]) for p in passages])
    cited = cited_spans(a.systems, papers)
    modes = ("blind", "gold_aware") + (("system_cited",) if a.systems else ())

    out = {}
    for q in gold:
        qid, group = q["question_id"], q["generation_group"]
        if a.groups and group not in a.groups:
            continue
        refs = {e for item in kgbench.items(q) + q.get("optional_context", []) for s in item["evidence_sets"] for e in s}
        spans = [evidence[e] for e in refs]
        points = " ".join(item.get("meaning", "") for item in kgbench.items(q))
        pool = {}
        hit = [i for i, p in enumerate(passages)
               if any(pp == p["paper"] and s < p["end"] and e > p["start"] for pp, s, e in cited.get(qid, []))]
        searches = [("blind", index.top(tokens(texts[qid]), a.k)),
                    ("gold_aware", index.top(tokens(texts[qid] + " " + points), a.k))]
        if a.systems:  # cited paragraphs not found above, ranked by the blind (question-only) score
            seen = {i for _, found_top in searches for i, _ in found_top}
            searches.append(("system_cited", index.top(tokens(texts[qid]), a.k_cited,
                                                       among=[i for i in hit if i not in seen])))
        for mode, found_top in searches:
            for rank, (i, score) in enumerate(found_top, 1):
                p = passages[i]
                c = pool.setdefault(i, {"paper": p["paper"], "start": p["start"], "end": p["end"],
                                        "group": p["paper"].split("_")[0],
                                        "gold_evidence": sorted(e for e in refs if evidence[e]["paper_id"] == p["paper"]
                                                                and evidence[e]["start"] < p["end"]
                                                                and evidence[e]["end"] > p["start"]),
                                        "ranks": {}})
                c["ranks"][mode] = rank
        cands = sorted(pool.values(), key=lambda c: min(c["ranks"].values()))
        for c in cands:
            c["in_gold"] = bool(c["gold_evidence"])
            c["other_group"] = c["group"] != group
        found = {e for c in cands for e in c["gold_evidence"]}
        out[qid] = {"group": group, "question": texts[qid], "gold_evidence": sorted(refs),
                    "gold_evidence_found": {m: sorted({e for c in cands if m in c["ranks"] for e in c["gold_evidence"]})
                                            for m in modes},
                    "gold_evidence_missed": sorted(refs - found), "candidates": cands}

    def frac(mode):
        tot = sum(len(v["gold_evidence"]) for v in out.values())
        return round(sum(len(v["gold_evidence_found"][mode]) for v in out.values()) / tot, 3) if tot else None
    summary = {"questions": len(out), "passages_indexed": len(passages), "k": a.k,
               "gold_evidence_recall": {m: frac(m) for m in modes},
               "not_in_gold_candidates": sum(not c["in_gold"] for v in out.values() for c in v["candidates"]),
               "other_group_candidates": sum(c["other_group"] for v in out.values() for c in v["candidates"]),
               "questions_with_other_group_candidate": sum(any(c["other_group"] for c in v["candidates"]) for v in out.values())}
    report = {"step": "candidates-v2" if a.systems else "candidates-v1",
              "search": "BM25 paragraphs, blind + gold_aware" + (" + system_cited" if a.systems else "") + ", pooled",
              "systems": [str(d) for d in a.systems], "k_cited": a.k_cited if a.systems else None,
              "corpus": corpus, "summary": summary, "questions": out}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=1) + "\n")
    print(a.out, json.dumps(summary))


if __name__ == "__main__":
    main()
