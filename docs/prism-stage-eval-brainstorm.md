# Brainstorm prompt: stage-by-stage evaluation for N and PaperQA2 (prism-style)

Paste everything below the line into a fresh agent session started in the repo root
`/mnt/ceph/storage/data-tmp/2026/xepi3167/thesis/thesis-research-agent`.

---

You are helping me design an evaluation, not build it yet. Brainstorm with me, read code to ground every idea,
and end with a short design proposal. Do not edit code, run LLM calls or commit anything.

## Goal

Compare two question-answering systems over a small corpus of made-up scientific papers, **stage by stage**, so we
can say where each system wins or loses (finding the right papers, finding the right passages, reading them
correctly, writing a complete and careful answer), not just which final answer is better. Use as little
LLM-as-judge as possible: prefer code checks against character offsets, ids and values we already know. Where a
model judge is unavoidable, keep its task atomic (one proposition vs one answer), fixed (same judge model and
prompt for both systems) and measurable (agreement on a sample).

## The two systems

1. **N, our evidence agent** (`backend/evqa/research`, run as `python -m evqa.research`; read
   `docs/architecture.md` section 2). Stages: A `structure.py` splits papers into sections, paragraphs (numbers
   with character offsets) and tables (rows, cells); B `index.py` BM25 search and exact find; C `agent.py` a loop,
   one model call per turn with tools search/find/outline/read/raw (turn limit now 50); D/E `execute.py` checked
   computing where every number is a reference like `P4/T2/r3c2` resolved by code to exact characters, plus checks
   (conflicting reports used or dismissed, scope declared, evidence was read); F finish (computed result / not
   reported / points); G output: status, sentence, values, evidence spans, full trace, cost. Model: claude-haiku-5-5.
2. **PaperQA2** (the open-source `paper-qa` package; our wrapper in `backend/evqa/baselines`). Stages: chunking and
   embedding (embedding model Qwen3-Embedding-0.6B served on our GPU node), retrieval of chunks, per-chunk
   "evidence" summaries with relevance scores (RCS), answer with citations; optional agent mode that repeats
   search. Model: claude-haiku-5-5. The wrapper maps each retrieved chunk back to character offsets in paper.md
   (`find.jsonl`).

## The existing scorer: prism (`services/thesis-scorer`)

Read `services/thesis-scorer/README.md`, the module docs of `src/thesis_scorer/structured.py` and `text.py`, and
`backend/evqa/baselines/__init__.py`. Per gold fact it scores layers and names the first layer that lost it:

- L0: the fact is written in its paper at a known span. L1: a passage the system read overlaps that span; plus
  paper recall. L2: extracted value with the right subject/measure/setting (staged pipelines only). L3: per-type
  answer rules. L3-text: an LLM reader pulls numeric claims from any answer text, code matches them to gold values
  (F1). Blame and an "advisor" check of question understanding. Bootstrap 95% intervals; paired compare.
- Gap 1: L2, structured L3 and advisor need a `spec/rows` output that only the older staged pipeline wrote;
  N (research agent) and PaperQA2 have neither, so today they share only L1 and L3-text.
- Gap 2: prism checks numbers and paper lists only. It cannot score claim questions (below).

## Where the gold comes from: our paper factory (`services/paper-factory`)

All papers are synthetic; truth is known because we generated it. Two generators, two kinds of gold:

1. **Number questions** (older generator `src/paperfactory/grow/`, corpus `data/dataset/webis/`, keys in
   `data/seed/webis/`). Code builds a fact table (systems, datasets, settings, numbers); Haiku writes prose
   around number tokens; code renders tables (including multi-level headers and rows damaged on purpose) and
   records each number's character span. Gold is computed by code. Question types (`backend/evqa/contracts.py`
   `QuestionType`): **lookup, best, effect, trend, list**, plus not-reported traps (**absent, near_miss,
   out_of_scope**) that check for hallucinated values.
2. **Claim questions** (knowledge-guided generator `src/paperfactory/kgbench/`, read its README.md and
   CONTRACT.md). A compact scientific world is generated, then 3 related papers (different years, citing earlier
   ones), an integrity check, then questions written from the papers and semantic gold. Example run:
   `runs/kgbench/simplified_legal_002` (3 papers on legal dense retrieval, 19 released questions).
   - `public/questions.json`: `{id, question}` only. `public/papers/paper_[abc].md`.
   - `private/gold.json` per question: `category` (seen: factual, methodology, explanation, scope_limitations,
     contradiction_uncertainty, claim_verification, conceptual, synthesis), `reference_answer`,
     `required_propositions[{id, meaning, evidence_sets}]`, `essential_qualifications[{text, evidence_sets}]`,
     `optional_context`, `unjustified_conclusions` (wrong overclaims), `verdict` for claim checks
     (e.g. insufficient_support / contradicted), `min_papers`, `papers_options`, `cross_paper`.
     `evidence_sets`: outer list = OR (any one set suffices), inner list = AND (all ids needed).
   - `private/ledger.json` `evidence[]`: `{id: E001, paper_id, passage, section, quote, start, end, sha256}` —
     verbatim quotes with character offsets into the exact paper version.
   - A Fable review of this run (`reviews/simplified_legal_002_quality_review.md`) found gold defects to keep in
     mind: some required propositions ask for more than the question, some "essential" qualifications are not
     essential, one multi-approach gold is incomplete.

## Rules that constrain the design

- Keys out: nothing from `private/` or `data/seed/` may reach an answering system. The scorer may read them.
- Production/answering model is claude-haiku-5-5 only. A stronger judge model may be used for evaluation only.
- The test set is frozen (`runs/research/test/freeze.sha256`); do not tune on test questions.
- Never print or read secrets (`.env`, `llm-setup/.env`); `llm-setup/` is read-only.

## What I want from the brainstorm

1. A stage map that both systems can be put on (e.g. paper retrieval → passage retrieval → evidence selection →
   reading/extraction → answer composition → citation), and for each stage: what each system logs today, what
   it would need to log, and the code-only metric (offset overlap with ledger/L0 spans, evidence-set
   satisfaction with AND/OR, citation precision, value match, cost/latency).
2. How to score claim questions with minimal judging: e.g. evidence-set coverage by code; proposition coverage
   by one atomic judge call per (proposition, answer); qualification kept; overclaim detection against
   `unjustified_conclusions`; "not answerable" handling. Say what code alone can and cannot decide.
3. How to make N and PaperQA2 comparable when their internals differ (agent turns vs one retrieval pass;
   computed values vs free text), and how to attribute blame per stage.
4. Judge reliability: sample size for a stronger-model re-check, agreement statistic, how to report it.
5. Risks: gold defects inflating misses, offset drift, PaperQA2 chunk mapping failures, small-sample intervals.

Answer first with a 1-page proposal (stages × metrics table, what is code vs judge, what changes to prism and to
each system's logging), then open questions for me. Keep it concrete; cite the files you read.
