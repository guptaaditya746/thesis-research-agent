# Prompt: per-stage (prism-style) evaluation of N vs PaperQA2 on kgbench prose gold

You are helping design and fix a per-stage evaluation for two question-answering systems over synthetic
scientific papers. Work in `/mnt/ceph/storage/data-tmp/2026/xepi3167/thesis/thesis-research-agent`. Read
`AGENTS.md` first and follow it (Haiku `claude-haiku-5-5` only for any LLM call; never print secrets; nothing
under `private/` or any gold may reach an answering system; do not edit `services/paper-factory`).
Start by reading files and proposing; do not change scorer code until the proposal is agreed.

## Goal

For every question, tell at which stage each system lost the answer, with as little LLM-as-judge as possible:

| Stage | Question it answers |
|---|---|
| L0 | Is the answer in the papers? (gold evidence passages exist in the ledger) |
| Paper | Did the system open the paper(s) the gold needs? |
| L1 Find | Did the text it was shown cover the gold evidence passages? |
| L2 Extract | Did it pull the needed facts out of that text? |
| L3 Answer | Does the final answer state the gold points and essential qualifications, without contradiction? |
| Blame | First stage that failed |

## Data (all paths relative to the repo root)

Gold, from the generator (10 collections H01..H10, 3 papers each, 181 questions in total, all status `ok`):
- `runs/kgbench/heldout_H??/public/papers/`: the papers (public).
- `runs/kgbench/heldout_H??/public/questions.json`: the questions (public).
- `runs/kgbench/heldout_H??/private/gold.json`: per question, `reference_answer`,
  `required_propositions` (`id`, `meaning`, `evidence_sets`), `essential_qualifications`, `optional_context`,
  `category`, `min_papers`. In `evidence_sets` the outer list is OR and each inner list is AND, over evidence ids.
- `runs/kgbench/heldout_H??/private/ledger.json`: each evidence id → `paper_id`, `quote`, `start`/`end`
  (character offsets into the exact paper text) and `sha256`.
- Question kinds (`category`): explanation, synthesis, claim_verification, citation_fidelity, methodology,
  conceptual, scope_limitations, contradiction_uncertainty, implication, factual. Answers are prose. There are
  no numeric answer keys.

Predictions (`runs/kgbench/heldout_eval/full/`):
- `lib/public/`: the shared library both systems searched (all 30 papers, ids namespaced like `H05_PaperA`;
  `pqa_data/` holds PaperQA2's copy, ids like `h05papera`) and `questions.jsonl`. `lib/private/map.json` maps
  namespaced ids back to collection and paper.
- `N/answers/<H05_Q06>.json`: N records with `sentence` (the answer), `evidence`, `trace`, `seen` (paragraphs
  and tables shown in full), `start_context` (initial search context, newly saved), `searches`, `turns`, `cost`.
- `pqa/answers/<H05_Q06>.json`: PaperQA2 records (answer plus `contexts`: retrieved chunks of about 5000
  characters).
- `scorer_in/H05.N/`, `scorer_in/H05.pqa/`: records converted to the scorer's format by
  `runs/kgbench/heldout_eval/scripts/adapt_n.py` and `adapt_pqa.py`.
- `scores/H05.N.json`, `scores/H05.pqa.json`, `scores/H05.cmp.json`: scorer output per collection.
- Summary: `runs/kgbench/heldout_eval/summary.md`.

Scorer: `services/thesis-scorer`, README section "Simplified kgbench scoring", code
`src/thesis_scorer/kgbench.py`. It was run through `runs/kgbench/heldout_eval/scripts/score_gpu.py`, which
runs the same MiniLM NLI model (`cross-encoder/nli-MiniLM2-L6-H768`) on the GPU. The older numeric prism
(`thesis-scorer score`, layers L0/L1/L2/L3/L3-text/advisor/blame) expects number facts with settings, so it
cannot read this prose gold.

## Results so far (181 questions)

| | N | PaperQA2 |
|---|---|---|
| Paper pass | 96% | 99% |
| Median find recall | 1.00 | 1.00 |
| Claim coverage (NLI) | 0.26 | 0.03 |
| Rubric complete | 17 | 1 |

## The problems, with one worked example

Example: H05_Q06. Question: "What can and cannot be recovered in a reproduction test when an article shares its
data but not its analysis scripts?" Gold points: AP1 (data without scripts counts as data availability, not code
availability; evidence E008) and AP2 (the analysis can only be approximated from the methods text, so it is a
weaker test; evidence E027+E028).

1. **L3 judge misses paraphrases.** For each gold point, MiniLM NLI checks whether the answer entails it. N's
   answer nearly copies the gold wording, so it gets 2 of 2. PaperQA2's answer makes related points in other
   words, padded with citation strings like "(unknownauthorsUnknownyearh05papera chunk 1)", and gets
   entailment 0.02, so 0 of 2. Claim coverage is low for both systems (0.26 vs 0.03), which suggests the judge,
   not only the systems, is failing. Needed: a fairer L3 that handles paraphrase and long answers, strips
   citation noise, stays cheap and mostly deterministic, and is checked against human labels (the scorer has
   `audit-kgbench`; it has not been run yet).
2. **L1 Find is not comparable.** PaperQA2 was shown 11,126 source tokens on this question, N 554. With large
   chunks, covering the gold spans is easy, so both get 1.00 and the stage does not separate the systems. N's
   passages were also reconstructed from `seen`, not logged, although `start_context` is now saved and could be
   mapped exactly. Needed: a Find measure that accounts for how much text was shown (for example
   precision-like or token-normalized recall), plus exact N passage logging.
3. **L2 Extract is missing.** Neither system has an extract score. The scorer can score Extract only for
   PaperQA2 contexts with labeled source facts (`kgbench-source-facts`, which needs a human review). N does not
   log which facts it extracted. Needed: a stage definition that works for both systems.
4. **Blame cannot be computed** until L2 exists and L1/L3 are trustworthy.
5. **Paper stage noise.** `unneeded_papers` (extra papers opened) is recorded but not used. Decide whether it
   should count.

## What to deliver

A short proposal (at most one page) that gives, for each stage: the exact rule, its inputs from the files above,
whether it is deterministic or LLM-based, and how it would be validated. It should also give the order in which
to fix the problems and a small practice check on about 10 questions before rerunning all 181. Do not tune on
H01..H10 beyond that practice check without saying so.
