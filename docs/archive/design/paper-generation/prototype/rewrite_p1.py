"""Prototype (7 Dec 2026): rewrite paper P1 of the flexrank-demo build section by section, with code-made tables,
code-filled numbers, real Webis paragraphs as style examples, and a marker check per section. Throwaway; not repo code.

Usage: python rewrite_p1.py OUT_DIR
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
URL = "http://127.0.0.1:4199/v1/chat/completions"
MODEL = "claude-haiku-5-5"

# ---------------------------------------------------------------- facts (from world.json; R1, R2 are gold for q1)
SLOTS = {
    "R1": "0.800",   # FlexRank nDCG@10, MS MARCO passage dev (evidence, q1)
    "R1s": "0.052",  # its spread over 10 runs
    "R2": "0.616",   # BM25 nDCG@10, same setting (evidence, q1)
    "R2s": "0.038",
    "R8b": "0.658",  # P4 (cited, disagrees): BM25 nDCG@10
    "R8f": "0.608",  # P4: FlexRank nDCG@10
    "DEPTH": "39",   # world: candidates per query (condition field)
}
FACTS = {
    "R1": "FlexRank reaches nDCG@10 = {R1} (± {R1s} over 10 runs) on MS MARCO passage dev",
    "R2": "BM25 reaches nDCG@10 = {R2} (± {R2s} over 10 runs) on the same queries and setting",
    "C1": "an earlier study [6] found the opposite: BM25 {R8b} vs FlexRank {R8f} nDCG@10; this paper disagrees with it",
}

# ---------------------------------------------------------------- tables (code-made; every cell is a known fact)
T = {
"T1": """**Table 1.** Evaluation collections.

| Collection | Passages | Queries | Judgments | Judgment depth |
|---|---:|---:|---:|---|
| MS MARCO passage dev | 8,841,823 | 6,980 | 7,437 | sparse (≈1 per query) |
| TREC DL 2019 | 8,841,823 | 43 | 9,260 | pooled, graded 0–3 |
| TREC DL 2020 | 8,841,823 | 54 | 11,386 | pooled, graded 0–3 |""",
"T2": """**Table 2.** Effectiveness of re-rankers on top of BM25 (mean over 10 runs; ± is the standard deviation). Best per column in bold. † marks a significant improvement over BM25 (paired t-test, p < 0.05, Holm-corrected).

| Method | MS MARCO dev nDCG@10 | MS MARCO dev MRR@10 | DL 2019 nDCG@10 | DL 2020 nDCG@10 |
|---|---:|---:|---:|---:|
| BM25 | {R2} ± {R2s} | 0.551 | 0.506 | 0.488 |
| TermWeaver [7] | 0.684† | 0.612† | 0.641† | 0.622† |
| DuoScore [8] | 0.752† | 0.689† | 0.702† | 0.688† |
| FlexRank (ours) | **{R1} ± {R1s}**† | **0.731**† | **0.728**† | **0.715**† |""",
"T3": """**Table 3.** Ablation on MS MARCO passage dev (nDCG@10).

| Variant | nDCG@10 | Δ |
|---|---:|---:|
| FlexRank (full) | {R1} | – |
| fixed depth (100 candidates) | 0.771 | −0.029 |
| without stopping-score calibration | 0.783 | −0.017 |
| without list context in the stopping head | 0.759 | −0.041 |""",
"T4": """**Table 4.** Cost of re-ranking on MS MARCO passage dev: mean candidates scored per query and mean latency per query on one GPU.

| Method | Candidates scored | Latency (ms) |
|---|---:|---:|
| DuoScore, fixed depth 100 | 100 | 412 |
| FlexRank, fixed depth 100 | 100 | 398 |
| FlexRank, adaptive depth | {DEPTH} | 168 |""",
"T5": """**Table 5.** Training and inference settings.

| Setting | Value |
|---|---|
| Encoder | T5-base (220M parameters) |
| Learning rate | 3e-5 |
| Batch size | 32 |
| Maximum depth | 100 |
| Stopping threshold τ | 0.35 |
| Runs | 10 seeds |""",
}

REFS = [
    "[1] S. Robertson and H. Zaragoza. The probabilistic relevance framework: BM25 and beyond. Foundations and Trends in IR, 2009.",
    "[2] T. Nguyen et al. MS MARCO: A human generated machine reading comprehension dataset. CoCo@NIPS, 2016.",
    "[3] N. Craswell et al. Overview of the TREC 2019 deep learning track. TREC, 2019.",
    "[4] R. Nogueira, Z. Jiang, R. Pradeep, J. Lin. Document ranking with a pretrained sequence-to-sequence model. Findings of EMNLP, 2020.",
    "[5] O. Khattab and M. Zaharia. ColBERT: Efficient and effective passage search via contextualized late interaction over BERT. SIGIR, 2020.",
    "[6] L. Okafor and M. Lindqvist. Revisiting cross-encoder re-ranking depth. 2022.",
    "[7] J. Haldane and P. Iyer. TermWeaver: learned term weights for first-stage retrieval. 2021.",
    "[8] S. Moreau and K. Tanaka. DuoScore: pairwise cross-encoders at scale. 2022.",
    "[9] J. Devlin, M. Chang, K. Lee, K. Toutanova. BERT: Pre-training of deep bidirectional transformers for language understanding. NAACL, 2019.",
    "[10] T. Formal, B. Piwowarski, S. Clinchant. SPLADE: Sparse lexical and expansion model for first stage ranking. SIGIR, 2021.",
]

STYLE = """Pre-trained transformers have ushered in a new era in information retrieval: with a sufficient amount of training data, transformer-based re-ranking models can significantly outperform traditional retrieval models [24]. Two classes of re-rankers are implemented using pre-trained transformers [25]: (1) pointwise re-rankers that predict the relevance of a document d to a query q, and (2) pairwise re-rankers that predict which of two documents is more relevant to q.

Learning to Rank. Since decades, machine learning has been applied to improve retrieval effectiveness [17, 25]. Traditional feature-based learning-to-rank models evolved from pointwise over pairwise to listwise approaches [26]. While feature-based models are still successful [35], the recent promising retrieval effectiveness results of pre-trained transformer models [25] has shifted the community's focus away from feature-based learning to rank.

We conduct two experiments to evaluate the suitability of sampling and aggregation methods for efficient pairwise re-ranking. The first experiment (Section 5.1) explores the properties of the comparison sets inferred for each of the three corpora. This supplies context to the ranking effectiveness evaluation in the second experiment (Section 5.2)."""

PAPER = """Title: FlexRank: Query-Adaptive Re-Ranking Depth for Cross-Encoders
Venue: ECIR 2023. Authors: R. V. Adeyemi, W. Brennan.
Idea (fixed; do not change): FlexRank is a cross-encoder re-ranker over BM25 candidates that decides per query how many candidates to score. A small stopping head reads the scores seen so far (list context) and outputs a calibrated stopping score; scoring stops when it exceeds a threshold τ. Trained with a ranking loss plus a stopping loss. Main claim: adaptive depth keeps or improves effectiveness while scoring far fewer candidates."""

SECTIONS = [
    ("Abstract", "One paragraph, 150-200 words. Problem, idea, main result with both numbers, efficiency gain.", ["R1", "R2"], [], 0),
    ("1 Introduction", "4-5 paragraphs. Motivate re-ranking depth cost; state the gap; describe FlexRank in one paragraph; end with a numbered list of 3 contributions. Cite [1] [2] [4] [5] [9].", [], [], 0),
    ("2 Related Work", "3 paragraphs with bold run-in headings (Cross-encoder re-ranking. / Efficient re-ranking. / Adaptive computation.). Cite [4] [5] [6] [7] [8] [9] [10]. Mention that [6] reported BM25 ahead of FlexRank-style depth pruning, and that this paper disagrees.", ["C1"], [], 0),
    ("3 FlexRank", "Method section, 3-4 paragraphs plus maths. Give 3 numbered LaTeX display equations ($$...$$): the cross-encoder score s_i, the stopping score from the list context, and the training loss L = L_rank + λ L_stop. Then an algorithm box in a ```text code block titled 'Algorithm 1: FlexRank inference'. Use symbols, not decimal numbers.", [], [], 0),
    ("4 Experimental Setup", "3 paragraphs: collections (refer to Table 1, cite [2] [3]), baselines (BM25 [1], TermWeaver [7], DuoScore [8]), measures and significance testing, implementation (refer to Table 5 in the appendix).", [], ["T1"], 0),
    ("5 Results", "3 paragraphs. Discuss Table 2: the main comparison with both numbers, the other collections in words, where the gain is largest. Then Table 4: efficiency, the mean depth {DEPTH} vs 100. Refer to the tables by number.", ["R1", "R2"], ["T2", "T4"], 0),
    ("6 Ablation and Analysis", "2 paragraphs on Table 3: which component matters most and why. Refer to Table 3.", [], ["T3"], 0),
    ("7 Limitations", "1 paragraph: sparse MS MARCO judgments, one first-stage retriever, one encoder size, latency measured on one GPU.", [], [], 0),
    ("8 Conclusion", "1 paragraph, no new numbers.", [], [], 0),
]

SYSTEM = """You write one section of an information-retrieval research paper (SIGIR/ECIR/NeurIPS style). Write like an experienced IR researcher: precise, varied sentences, no filler, no hype.

Rules:
- Numbers: write every number that is given as a slot exactly as the slot token, e.g. {R1}. Never write a decimal number yourself; never invent results.
- Facts to state in this section: wrap each sentence that states it as ⟦ID⟧sentence⟦/ID⟧ (e.g. ⟦R1⟧...⟦/R1⟧). Word it naturally in your own words.
- Tables: put the token [[T2]] on its own line where the table goes, and refer to it in the text as "Table 2".
- Citations: only the bracketed numbers listed in the task, e.g. [4].
- Do not repeat what earlier sections already said; do not re-introduce FlexRank after the Introduction.
- Banned phrases: "the central claim of this paper", "in this paper we", "delve", "crucial", "notably", "it is worth noting", "plays a pivotal role", "landscape".
- Output only the section body in Markdown (no section heading)."""


def ask(user: str) -> str:
    body = json.dumps({"model": MODEL, "messages": [{"role": "system", "content": SYSTEM},
                                                    {"role": "user", "content": user}]}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.load(r)["choices"][0]["message"]["content"].strip()


def problems(text: str, facts: list[str], tables: list[str]) -> list[str]:
    out = []
    for f in facts:
        if f"⟦{f}⟧" not in text or f"⟦/{f}⟧" not in text:
            out.append(f"fact {f} is not wrapped as ⟦{f}⟧...⟦/{f}⟧")
    for f in facts:
        for s in re.findall(r"\{(\w+)\}", FACTS.get(f, "")):
            if "{" + s + "}" not in text:
                out.append(f"slot {{{s}}} for fact {f} is missing")
    for t in tables:
        if f"[[{t}]]" not in text:
            out.append(f"table token [[{t}]] is missing")
        if f"Table {t[1:]}" not in text:
            out.append(f"the text never refers to Table {t[1:]}")
    if re.search(r"(?<![\w{.])0\.\d{2,}", text):
        out.append("contains a decimal number written directly; use the slot tokens only")
    for b in ["central claim of this paper", "delve", "notably", "it is worth noting", "pivotal", "landscape"]:
        if b in text.lower():
            out.append(f"uses the banned phrase '{b}'")
    return out


done: list[tuple[str, str]] = []
log = []
for title, task, facts, tables, _ in SECTIONS:
    fact_lines = "\n".join(f"- {f}: {FACTS[f]}" for f in facts) or "- none"
    so_far = "\n\n".join(f"## {t}\n{b}" for t, b in done) or "(none yet)"
    user = (f"Paper:\n{PAPER}\n\nSection to write: {title}\nTask: {task}\n\nFacts to state here (keep the slot tokens):\n"
            f"{fact_lines}\n\nAvailable slots: " + ", ".join("{" + k + "}" for k in SLOTS) +
            f"\nTables to place here: {', '.join(tables) or 'none'}\n\nReferences you may cite:\n" + "\n".join(REFS) +
            f"\n\nStyle examples from real IR papers (style only; do not copy content or numbers):\n{STYLE}\n\n"
            f"Sections written so far:\n{so_far}")
    text = ask(user)
    bad = problems(text, facts, tables)
    attempts = 1
    if bad:
        text = ask(user + "\n\nYour previous answer:\n" + text + "\n\nIt failed these checks; fix only these:\n- " +
                   "\n- ".join(bad))
        bad = problems(text, facts, tables)
        attempts = 2
    log.append({"section": title, "attempts": attempts, "problems": bad})
    done.append((title, text))
    print(title, "attempts", attempts, "problems", bad, flush=True)

# ---------------------------------------------------------------- assemble: tables, numbers, markers -> positions
md = "# FlexRank: Query-Adaptive Re-Ranking Depth for Cross-Encoders\n\nR. V. Adeyemi, W. Brennan · ECIR 2023\n\n"
for title, body in done:
    md += f"## {title}\n\n{body}\n\n"
md += "## Appendix A: Settings\n\n[[T5]]\n\n## References\n\n" + "\n\n".join(REFS) + "\n"
for k, v in T.items():
    md = md.replace(f"[[{k}]]", v)
marked = md
for k, v in SLOTS.items():
    md = md.replace("{" + k + "}", v)
    marked = marked.replace("{" + k + "}", v)
positions = []
clean = ""
i = 0
for m in re.finditer(r"⟦(\w+)⟧(.*?)⟦/\1⟧", md, flags=re.S):
    clean += md[i:m.start()]
    start = len(clean)
    clean += m.group(2)
    positions.append({"fact": m.group(1), "start": start, "end": len(clean), "text": m.group(2)})
    i = m.end()
clean += md[i:]
clean = re.sub(r"⟦/?\w+⟧", "", clean)
(OUT / "P1.md").write_text(clean, encoding="utf-8")
(OUT / "P1.marked.md").write_text(marked, encoding="utf-8")
(OUT / "positions.json").write_text(json.dumps(positions, indent=1, ensure_ascii=False), encoding="utf-8")
(OUT / "log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
print("words", len(clean.split()), "facts placed", len(positions))
