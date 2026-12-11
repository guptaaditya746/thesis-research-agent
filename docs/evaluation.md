# Evaluation

How EVQA is judged, and what came out. Raw outputs of every run were kept under `runs/research/<set>/run<k>/`.

**State on 10 Dec 2026.** `runs/research/`, `runs/grow50-eval/`, `data/{dataset,seed}/webis100` and
`data/{dataset,seed}/grow50` are not on disk any more. The numbers below were copied from those folders
before; they cannot be re-checked against their source files until the folders are restored. The case study
reports are kept in `runs/case-study-old/`. New collections come from `paperfactory.kgbench` and are scored as
described in "kgbench collections" at the end.

## Question sets (`data/seed/webis100/questions/`)

| Set | Questions | Papers | Use |
|---|---|---|---|
| dev (dev2 runs) | 33 | P21-P40 | practice: prompts and code were tuned on it |
| test | 81, written by a separate author who never saw the systems; keys by code | P41-P100 | final numbers; frozen 9 Dec 2026, hashes in `runs/research/test/freeze.sha256` |
| heldout | old 19 questions | P1-P20 | regression |

Test question types: lookup 21, effect 15, best 15, trend 15, list 15. 69 do not name the paper, 19 need two or
more papers. Some sit on damaged rows, values only in a figure (answer: not reported), or settings left open
(policy: the default value alone, or all values, are both right if the answer says others exist).

## Systems (arms)

| Arm | What |
|---|---|
| N | research agent + checked computing (the system under test) |
| F | same agent, answers in its own words with cited evidence |
| N1, S | one-call versions of N and F |
| A | simple answerer: one search, one answer call, code checks (`experiments/compiler-eval/arms.py`, minimal-answer-v2) |
| L | older compiler-lite system (run once) |
| PaperQA2 | `baselines/`, see case study |

All use `claude-haiku-5-5`, no thinking, `EVQA_MAX_CALLS=50`, a fresh call cache per run.
These arms ran the old agent (before the 10 Dec 2026 redesign); `run_set.sh` and the hidden-row script
`controlled.py` were removed with it and stay in git history (commit 8d30b50cd). The redesigned agent runs with
`python -m evqa.research batch` (see `docs/system-n-redesign.md` §12).

## Scoring (`experiments/research-eval/score.py`, rules version 2, fixed 8 Dec 2026)

No model call. One outcome per question and arm: **fsc** (right and the cited characters hold the gold fact),
right_unsupported, right_unflagged, wrong / wrong+q, unsupported (gave a value where the paper has none),
abstained / abstained_ok, gave_up (ran out of turns or failed its own checks), error. Full rules in the
scorer's docstring.

## Results

Practice (dev2, run 1, 33 questions): N 32, F 32, S 32, N1 22, A 20, L 11 fsc. Practice is not evidence: the
systems were shaped on it.

**Test (run 1, 81 questions, 9 Dec 2026)**, `runs/research/test/run1/scores.md`:

| Arm | fsc | right, unsupported | wrong | abstained | gave up | calls |
|---|---|---|---|---|---|---|
| F | 62 | 18 | 1 | 0 | 0 | 223 |
| N | 52 | 15 | 10 | 2 | 2 | 261 |
| S | 48 | 15 | 3 | 15 | 0 | 81 |
| A | 26 | 14 | 12 | 29 | 0 | 135 |
| N1 | 22 | 9 | 4 | 15 | 31 | 81 |
| L | 12 | 1 | 13 | 53 | 0 (2 errors) | 505 |

One run only. On new papers the free-answer agent F beats N. Six of N's ten wrong answers come from one gap:
numbers cited from a paragraph carry no subject name, so "which one?" questions end with an empty name (issue #19;
t38, t40, t41, t68, t72, t78). Others: subjects laid out as columns (t39, t50), mean given for a requested spread
(t21), one value given where papers disagree (t04). Not fixed: a fix is a prompt change and needs a new practice
run first.

## New corpus grow50: 81 general questions (9 Dec 2026)

Corpus `data/dataset/grow50` (P1–P50): 7 seeded lines + 5 user request forms (`data/seed/grow50/requests/`, 3
papers each). It was built with real section layouts and with facts repeated in the abstract, introduction, related
work and conclusion (`paperfactory.grow` `variety.py`, `request.py`). All 25 user answers hold in the written papers.
The questions (`data/seed/grow50/questions/general.*`, by `general.py`) are lookup 21, difference 15, best 15,
trend 15 and list 15. They are phrased generally; where the papers hold several values, the gold lists them all.
One run (`runs/grow50-eval/run1/scores.md`):

| arm | right | of which fsc | wrong (+q) | abstained | gave up | lookup | diff | best | trend | list |
|---|---|---|---|---|---|---|---|---|---|---|
| N (agent) | 47 | 31 | 23 | 4 | 7 | 12 | 12 | 6 | 15 | 1 |
| PaperQA2 (MiniLM, GPU) | 57 | 54 | 20 | 4 | 0 | 18 | 9 | 12 | 13 | 3 |

N fails where every point must be gathered across papers: all values of a system 1/8, lists 1/15. PaperQA2 gets
those 8/8 and 3/15, but loses reproduction gaps (5/8 against 8/8). Limits: one run; PaperQA2's tool calls are
emulated; its evidence is whole chunks (up to 5,000 characters), so "supported" is easier for it to reach; a Haiku
reader (`paperqa_arm.py`) extracts its values. PaperQA2 used 6.5M input tokens against N's 3.7M, with a median of
195 s per question against 60 s.

## Case study

Two case studies, one run per system each. Both show behaviour on one storyline; neither is a performance comparison.

**Old corpus, webis100** (`runs/case-study-old/evaluation-report.md`). Zennet-large on Hal-News: P37 reports 0.518, P39
reproduces 0.509. Four frozen questions. EVQA 4 of 4 right with the right cells (13 calls). PaperQA2 answered
"I cannot answer" four times (223 calls); that run used keyword matching only (no embedding model) and emulated tool
calls, so it is not a fair picture of PaperQA2. A re-run with a local embedding model
(`st-multi-qa-MiniLM-L6-cos-v1`) got cs1 right (0.518); the other three were not re-run.

**New corpus, grow50** (`runs/case-study-old/grow50-report.md`, 9 Dec 2026). User request r1-legal: P36 Quillrank, P37
Vexmora, P38 replication. Five new frozen questions, one per type, keys by code. EVQA: 4 right (3 fsc; 1 counted
unsupported because its citation "6.3" misses the "%" of the key's span), 1 gave up on the list question after its
own checks refused a correct reading; 16 calls. PaperQA2 with MiniLM on the GPU: 3 right (3 fsc), 2 "I cannot
answer" because the passage with the table rows was not kept; 212 calls. No wrong value from either. Limits: one
run, emulated tool calls, PaperQA2's evidence is whole passages, a Haiku reader extracts its values.

## kgbench collections (`runs/kgbench/<run>/`)

A collection is one idea turned into a few papers and questions (`public/`) with semantic gold (`private/`:
`gold.json`, `ledger.json`, `manifest.json`). Manifest status `ok` = a verified collection; `development_only`
(a paper keeps a material defect), `insufficient_questions` (fewer than 8 kept), `integrity_failed` and `failed`
are not.
The H01-H10 gold is validated across the whole corpus and corrected through a versioned overlay
(`runs/kgbench/validation/gold_fixes.json`; gold.json is never changed): see
[kgbench-validation.md](kgbench-validation.md).
The plan for the held-out ideas was fixed before any run: `reports/final/evaluation_protocol.md` (frozen list
`reports/final/heldout_ideas_v2.jsonl`, hash in `heldout_ideas_v2.sha256`).

Scoring is done by `services/thesis-scorer` (README, "Simplified kgbench scoring"), in its own env:

```sh
cd services/thesis-scorer && uv sync --extra kgbench
uv run thesis-scorer score-kgbench RUN ANSWERS_DIR --out report.json      # one answer JSON per question (key `qid`)
uv run thesis-scorer compare-kgbench BASE_REPORT OTHER_REPORT --out comparison.json   # paired wins, ties, losses
uv run thesis-scorer audit-kgbench BASE_REPORT OTHER_REPORT --out audit.json          # 8 questions for two reviewers
```

- Answer: a local NLI model (MiniLM) checks the answer text against each required proposition and essential
  qualification of the gold; `rubric_complete` = all are stated, none contradicted, no listed overclaim.
- Paper and Find: from what the system read. A PaperQA2 record (`contexts`) is scored for both when every chunk
  maps to exactly one place in its paper; otherwise at most Paper. An N record (`python -m evqa.research`:
  `sentence`, `seen`) gives the opened papers only, so Paper is scored and Find is not; Find for N needs a record
  of the exact text shown (`papers_opened`, `passages`), which the research agent does not write yet.
- Layout: the answering systems read `<corpus>/P1/paper.md`, a collection has `public/papers/paper_a.md`. The
  scorer reads `P1` as `PaperA`, `P2` as `PaperB`, and so on. The scripts that copy a collection into that layout
  and turn the outputs into answer files are in `runs/kgbench/heldout_eval/scripts/` (not checked in).
- The reports and the gold are private: they never go to an answering system.

No kgbench result is recorded here yet.

## Still to do

- More runs once issue #19 is decided.
