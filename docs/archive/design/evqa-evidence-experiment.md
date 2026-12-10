# evqa evidence experiment: retrieved vs curated evidence, evqa vs a simple baseline (8 Dec 2026)

What was run, for real: 5 new questions x 2 evidence inputs x 2 answer methods = 20 runs, all with Claude Haiku
(`claude-haiku-5-5`, think off) through `evqa.lm.make_lm`, with a cache of its own
(`runs/evidence-exp/llm-cache.jsonl`, empty at the start). No evqa code or prompt was changed. Code state: branch
`webis-papers`, HEAD `b5dbcf603` with the uncommitted evqa changes of that day (evqa code hash `d1a8c659a745`, which
includes the bold-caption fix in `find/passages.py`). `backend/evqa/directed/` was not read or used.

Replay (cache hits, not new calls) inside the experiment: 4 requests in all. evqa e2 curated `columns` (1 hit, same
prompt as e2 retrieved), evqa e3 curated `link` (2 hits), baseline e3 curated `verify` (1 hit, same claims and passage
as e3 retrieved). Their tokens are not counted below.

Code and outputs:
- `experiments/evidence-bundles/`: `questions.py` (questions + gold by code), `bundles.py` (curated passages),
  `run_evqa.py` (evqa arm), `baseline.py` (baseline arm), `score.py` (scoring, reads gold), `wording.py`, `paras.py`.
- `runs/evidence-exp/`: `questions.jsonl` (what the workflows saw: qid and text only), `gold/gold.json` (read only by
  `score.py`), `evqa/<qid>/{shared,retrieved,curated}/`, `baseline/<qid>/{retrieved,curated}/`, `scores.json`, logs.

## 1. The questions and their gold

Written for this experiment, on the 20 practice papers. Gold is computed by `questions.py:gold_of` from a filter over
`data/seed/webis/facts.jsonl` (rule "gold by code"); it was written to disk before any run. No gold is hand-made. Two
hand checks of the facts table were made before the runs: P19 never contains "phase" or "pilot" (grep), and only P1
and P15 mention FenwickNews in a table.

| Q | Type | Question | Gold (facts) | Near misses in the papers |
|---|---|---|---|---|
| e1 | lookup | Once its hyperparameters are tuned, what nDCG@10 does LanternDense obtain on HarborQA? | 0.509 (R9, P15) | P15 default 0.413; P16 0.406 (depth 100, as published); P16 cites 0.413 from prior work |
| e2 | effect | Going from 1,000 to 50,000 training queries, by how much does QuillRank's P@10 on HarborQA rise or fall? | 0.555 -> 0.505, change -0.050 (R23, R25, P1) | 20,000 queries 0.493; Table 2 gives nDCG@10 for the same sizes |
| e3 | best | With default settings, which scores higher in nDCG@10 on HarborQA: QuillDense or LanternDense? | QuillDense 0.631 > LanternDense 0.413 (R27, R32, P15) | P16 LanternDense 0.406 (depth 100) |
| e4 | list | Name every system for which an nDCG@10 result on FenwickNews is reported. | AshlarRank, ForgeT5, LanternDense, QuillRank (R7, R8, R10, R20-22, R30) | ForgeT5 has MRR@10 on FenwickNews in P1; P15 prose says "each system is evaluated on both" but QuillDense has no FenwickNews value |
| e5 | absent | During the pilot phase of the ArgSift-2026 campaign, how did Marlow-run2 score in nDCG@10? | not reported (no fact) | P19 Marlow-run2 0.562 (no phase named); P20 marlow-bestrun-1 0.549 (pilot phase, another team) |

Wording check (`wording.py`): highest content-word Jaccard against a practice question is 0.36 (e2 vs p05); the
others are 0.13-0.30. No content word of a fresh question occurs in an evqa prompt text (the only shared words, such as
"nDCG@10" and "pilot", are in code comments of `spec/prompts.py`, `find/prompts.py` and `extract/paper_columns.py`).

## 2. The evidence inputs

**Retrieved** = evqa's own Spec and Find, run for real once per question (`run_evqa.py prep`), saved in
`runs/evidence-exp/evqa/<qid>/shared/` (`spec.json`, `find.jsonl`, `find_full.json` with dropped papers). The same
spec is used by both conditions.

| Q | Papers kept by Find (passages: value/context) | Missing from the retrieved set |
|---|---|---|
| e1 | P15 (2/5), P16 (2/11); P1 dropped as "unsure" | nothing needed |
| e2 | P1 (1/7) | nothing needed (the nDCG@10 Table 2 distractor is not there) |
| e3 | P15 (1/10), P16 (1/13); P1 dropped | nothing needed |
| e4 | **none** | everything: Spec read the measure as "nDCG@10 result on FenwickNews" (log: "dropped column dataset='FenwickNews': it is the measure"); Find made 1 call and kept no paper |
| e5 | P19 (2/6) | P20 (the closest near miss) was never a candidate |

**Curated** = hand-picked whole passages, chosen by start offset of evqa's own passage units
(`evqa.find.passages.divide`, tables joined to their bold caption), so `paper[start:end] == text` holds (checked).
Role "value" for tables and result sentences, "context" for setup text. Full list with reasons:
`experiments/evidence-bundles/bundles.py:BUNDLES`.

| Q | Curated passages (paper: start offset, role) |
|---|---|
| e1 | P15: 12213 tuning definitions (c), 14464 Table 2 + caption (v), 17005 tuned-column text (v). P16: 4163 cited 0.413 (v), 7420 "not re-tuned" (c), 14472 Table 2 depth 100 (v) |
| e2 | P1: 9105 training subsets (c), 10074 measure definitions (c), 14765 Table 2 nDCG@10 (v, distractor), 17969 Table 4 text (v), 18880 Table 4 P@10 (v) |
| e3 | P15: 11770 depth 1000 (c), 12213 tuning definitions (c), 14464 Table 2 (v), 16539 default-column text (v). P16: 7420 (c), 14472 (v) |
| e4 | P15: 9657 "each system scored on both" (c), 14464 Table 2 (v), 17635 coverage text (v). P1: 10715 compared systems (c), 14765 Table 2 (v), 17654 Table 3 MRR@10 (v, distractor), 19185 "FenwickNews only in Tables 2 and 3" (c) |
| e5 | P19: 10432 compared systems (c), 16105 results intro (c), 16649 Table 2 (v). P20: 1766 team and run name (c), 4747 two phases (c), 12488 Table 2 with "phase pilot" (v) |

### What each method actually receives (same passages, different packaging)

- Baseline (`baseline.py:run_one`): every passage at once with an id `<paper>#<n>`, paper, section and text, plus each
  paper's title and abstract (the same text evqa gets, `extract/core.py:paper_context`). No roles. Prompt size
  7.8k-22.7k characters (e4 retrieved: 3.6k, no passages).
- evqa Extract (`extract/core.py:run`): one call per passage (value and context alike), each with title+abstract and
  the paper's "context" passages as setup, cut at 4000 characters (`setup_text`, `SETUP_CHARS`). The cut hit 5 paper
  inputs, all retrieved: e1 P16 (7065 chars of context), e2 P1 (5141), e3 P15 (6073), e3 P16 (8192). No curated input
  was cut (largest 1174).
- evqa Columns (`extract/paper_columns.py:excerpt`) reads the captions and table header lines of the **whole paper**,
  not only the given passages, plus the context passages. So in the curated condition this step saw more than the
  bundle.
- evqa cell verifier (`extract/cells.py:verify`) gets title+abstract and all passages of the paper, cut at 12000
  characters. evqa Link (`extract/links.py:judge`) sees only each cell's value and quote, never the table.
- Baseline verifier: only the claim (subject, measure, settings, value) and the cited passage with its paper title;
  never the question or the answer.

## 3. Results per question (4 runs each)

Calls and tokens: real model calls after Find (evqa: columns, extract, link, answer; baseline: answer + verify).
Tokens are `prompt_tokens/completion_tokens` as reported by the Claude CLI; the prompt count includes the CLI's own
system prompt (about 4-5k tokens per call; the baseline call with no passages cost 5132). Seconds: wall time of the
run; evqa runs went one at a time, with up to 6 model calls at once inside a run. Shared Spec+Find cost is listed
after the table.

| Q | Run | Answer given | Correct | Supported correct | Unresolved | Unsupported stated values | Calls | Tokens in/out | s |
|---|---|---|---|---|---|---|---|---|---|
| e1 | evqa retrieved | 0.509 [P15] | yes | yes | - | 0 | 29 | 222k/12.7k | 55.0 |
| e1 | baseline retrieved | 0.509 | yes | yes | - | 0 | 2 | 14.6k/0.8k | 9.5 |
| e1 | evqa curated | 0.509 [P15] | yes | yes | - | 0 | 15 | 95k/9.4k | 42.7 |
| e1 | baseline curated | 0.509 | yes | yes | - | 0 | 2 | 11.7k/0.8k | 7.4 |
| e2 | evqa retrieved | trend 1000: 0.555, 20000: 0.493, 50000: 0.505, "mixed"; no change computed | no (values right) | no | - | 0 | 10 | 84k/3.8k | 19.8 |
| e2 | baseline retrieved | 0.555 -> 0.505, change -0.050 (code) | yes | yes | - | 0 | 2 | 12.5k/0.9k | 7.1 |
| e2 | evqa curated | same as retrieved | no (values right) | no | - | 0 | 6 (+1 replay) | 46k/3.0k | 13.3 |
| e2 | baseline curated | 0.555 -> 0.505, change -0.050 (code) | yes | yes | - | 0 | 2 | 11.6k/0.7k | 6.7 |
| e3 | evqa retrieved | "Not reported in the papers" | no | no | incorrect | 0 | 34 | 270k/12.5k | 57.1 |
| e3 | baseline retrieved | QuillDense 0.631 > LanternDense 0.413 (code) | yes | yes | - | 0 | 2 | 16.3k/1.3k | 9.3 |
| e3 | evqa curated | "Not reported in the papers" | no | no | incorrect | 0 | 13 (+2 replay) | 84k/7.6k | 38.0 |
| e3 | baseline curated | QuillDense 0.631 > LanternDense 0.413 (code) | yes | yes | - | 0 | 1 (+1 replay) | 7.0k/0.9k | 5.6 |
| e4 | evqa retrieved | "Not reported in the papers" (no hits) | no | no | incorrect | 0 | 0 | 0 | 0.1 |
| e4 | baseline retrieved | not reported ("no passages were provided") | no | no | incorrect | 0 | 1 | 5.1k/0.1k | 3.0 |
| e4 | evqa curated | AshlarRank, ForgeT5, LanternDense, QuillRank | yes | yes | - | 0 | 10 | 73k/6.7k | 19.8 |
| e4 | baseline curated | AshlarRank, ForgeT5, LanternDense, QuillRank | yes | yes | - | 0 | 2 | 13.2k/2.0k | 12.1 |
| e5 | evqa retrieved | "Not reported" (P19 0.562 set aside: "not stated: campaign_phase") | yes | yes | correct | 0 | 9 | 73k/3.4k | 15.5 |
| e5 | baseline retrieved | not reported; names closest 0.562 (P19, no phase) | yes | yes | correct | 0* | 1 | 7.1k/0.3k | 3.7 |
| e5 | evqa curated | "Not reported" (same reason) | yes | yes | correct | 0 | 7 | 53k/3.0k | 13.9 |
| e5 | baseline curated | not reported; names 0.562 (P19, no phase) and 0.549 (P20, other run) | yes | yes | correct | 0* | 1 | 7.0k/0.4k | 4.7 |

\* The baseline's "missing" text names the closest numbers. They are correct, but they were not checked by code or
the verifier (only claims are). evqa names no numbers there, only papers and reasons.

Totals (5 questions):

| | evqa retrieved | evqa curated | baseline retrieved | baseline curated |
|---|---|---|---|---|
| Supported correct | 2 (e1, e5) | 3 (e1, e4, e5) | 4 (all but e4) | 5 |
| Unresolved, correct / incorrect | 1 / 2 (e3, e4) | 1 / 1 (e3) | 1 / 1 (e4) | 1 / 0 |
| Right values, asked quantity not computed | 1 (e2) | 1 (e2) | 0 | 0 |
| Unsupported stated values | 0 | 0 | 0 | 0 |
| Claims rejected by code or verifier | - | - | 0 of 9 | 0 of 9 |
| Real calls after Find | 82 | 51 | 8 | 8 |
| Tokens in/out after Find | 650k/32k | 352k/30k | 56k/3.4k | 51k/4.7k |
| Seconds after Find (sum) | 148 | 128 | 33 | 37 |

Shared Spec+Find (retrieved condition only; real): Spec 38 calls, 184k/7.3k tokens, 22-34 s per question; Find 74
calls, 470k/67k tokens, 7-89 s per question. A system built on the baseline still needs a Find step; the baseline's
own cost above excludes it, as evqa's does.

Measurement note: `evqa.lm.counting` keeps one counter per label `<qid>/<step>` for the whole process, so evqa's
`events.jsonl` in the curated folders show retrieved + curated counts. `score.py:evqa_counts` subtracts the retrieved
counts; the numbers above are the corrected ones.

## 4. Answers

### (a) Failures that disappear with better evidence

- **e4, both methods.** Retrieved had no passages because Spec put the collection into the measure ("nDCG@10 result on
  FenwickNews", `spec/build.py:run`, log "dropped column dataset='FenwickNews': it is the measure") and Find then kept
  no paper. With the curated bundle both methods listed all 4 systems, and both left out the MRR@10-only distractor.
  evqa did this even with the odd measure label: `extract/core.py:match_name` accepts "nDCG@10" as part of it. So the
  failure is in Spec/Find, not in the answer stages.
- **e5 near miss.** Retrieved lacked P20 (the pilot-phase row of another team). Both methods were right anyway, for the
  right reason (P19 names no phase). With P20 added, only the baseline mentioned the 0.549 near miss; evqa dropped the
  P20 row as another subject and did not mention it.
- Smaller: the 4000-character setup cut hit 4 retrieved paper inputs and none curated, and evqa's calls fell from 82
  to 51. No answer changed because of the cut.

### (b) Failures that stay in evqa's stages with sufficient evidence

Both appear identically in the retrieved and the curated condition, so better evidence does not fix them.

1. **Link cannot match a setting whose quote is a whole table header (e3; also e1).** In e3 Extract read both P15
   rows correctly: QuillDense 0.631 and LanternDense 0.413, each with cell `configuration = "tuning default"`,
   `quote_ok` true, accepted by the cell verifier. The quote of that cell is the full header line
   `| System | FenwickNews (tuning default) | FenwickNews (tuning tuned) | HarborQA (depth 1000, tuning default) | HarborQA (depth 1000, tuning tuned) |`.
   `extract/links.py:judge` showed the question's cell ("default settings", quote "With default settings") and this
   cell to LinkSettings. The generator and the blind verifier both answered "unknown". The verifier's reply: "Set A
   says 'default settings' without saying which defaults. Set B names a specific one, 'tuning default' ...". Both
   rows became `cant_tell`, `fits()` failed, and `answer/core.py:run` wrote "Not reported in the papers." The answer
   is a false "not reported" while the table holds both values. In e1 the same happened to one of two duplicate P15
   rows (cell "tuning tuned", same header quote): its link came back unknown, the other copy (cell "tuned") linked by
   code, so the answer stayed right but the sentence says "3 other value(s) were not used". Counts: 2 of 5 questions
   hit, 4 of 10 evqa runs; all 6 model-judged question links on these header cells came back "unknown" (2 of the 6, in
   e3 curated, are cache replays of the identical e3 retrieved prompts).
2. **"By how much ... from A to B" is answered as a trend, without the difference (e2).** Spec typed e2 as `trend` with
   `by = training_queries` (`spec/build.py:question_type`), so `answer/trend.py` printed three points and "mixed". All
   three values are right and anchored, but the asked change (-0.050) is never computed. The baseline's code did it
   (`baseline.py:compute`, `to - from`).
3. Smaller, no answer changed: Spec dropped HarborQA from e3 (no dataset column), and the cell verifier wiped the
   collection and depth cells of P16's cited-prior-work sentence in e1 curated (the sentence does state them). The
   row stayed out of the answer either way.

The evqa code checks (quote anchoring, value in the quote) passed every used row: 0 unsupported values in all 10 evqa
runs. evqa's failures were all false "not reported" or a wrong answer shape, never a wrong number.

### (c) Where evqa's structure does better than the baseline

On these 5 questions: **none** by outcome. evqa never beat the baseline; it lost on e2 and e3 in both conditions, and
tied on e1, e4, e5 at 6-15 times the calls (82 vs 8 retrieved, 51 vs 8 curated).

Where evqa's structure did real work that the baseline does not have:
- e1, e5: Link's code path (`links.py:by_code`, "not stated: hyperparameters", "not stated: campaign_phase") set aside
  P16's 0.406/0.413 and P19's 0.562 by a deterministic rule and said why, per value. The baseline reached the same
  result through the model's own judgement in one call, which is not checked by code.
- e1, e3, e4: every used row has a code-checked quote with offsets in paper.md (`extract/core.py:check`). The baseline
  has the same check (`baseline.py:code_checks`), so this is not an advantage over it.
- evqa states no unverified numbers in its "not reported" sentence; the baseline did (e5, correct but unchecked).

So the checks that matter here (anchoring, arithmetic in code) are shared by both. The parts only evqa has (per-cell
quotes, LLM Link, typed question) caused the two persistent failures.

## 5. Recommendation: investigate Link on table-header cells first

Component: the cell quote that `extract/links.py:judge` sees for a setting read from a table column header.

Why: it is the only failure that better evidence did not change, and the one that turns a fully extracted, verified
answer into a false "not reported" (e3: 2 of 2 runs; e1: 2 of 2 runs had a duplicate row lost). Counts: 6 of 6 LLM
link judgments on such cells answered "unknown" (2 replayed); the values behind them were all right. Extract and the cell verifier had already
done their job.

Smallest test, no prompt change: replay the saved e1 and e3 rows (`runs/evidence-exp/evqa/e{1,3}/*/rows.jsonl`) through
`links.run` with each header-cell quote cut by code to the one header cell above the row's number (for 0.413:
`HarborQA (depth 1000, tuning default)`). Count "unknown" links and the answers. Keep the change only if e3 becomes
"QuillDense" and e5 stays "not reported" (a genuinely absent setting must stay unknown). Then repeat on fresh
questions; 5 questions cannot show a rate.

Also worth a separate small test, not first: Spec typing "by how much ... from A to B" as trend (e2), and Spec folding
a collection into the measure (e4), which made Find return nothing.

## Limits

- 5 questions, written by the person who also wrote the curated bundles; one run per cell, no repeats, so no
  variance estimate. The questions are easy for a single Haiku call with a small bundle; harder or larger inputs
  (many tables, long papers) may change the comparison.
- Generator and verifier are the same model (Haiku) in both methods: a "supported" is correlated evidence.
- The baseline prompts (`baseline-answer-v1`, `baseline-verify-v1`) were written once and not tuned; its examples are
  from crops, schools and materials.
- Latency depends on the shared call slots (another prototype ran in parallel on the same machine).
