# Cost analysis: curated fixture B, run2 vs run3 vs run4 (measured only)

MANUALLY CURATED INTEGRATION-TEST OUTPUT. Papers were human-approved (see input/README.md); this is not an automatically generated collection.

Source: `calls_log.json` of `run2_baseline/private/` and of the two executions of run3 (`run3/private/attempt1_budget_stop/`, `run3/private/attempt2/`). No estimates. Tokens `in` include the Claude CLI's own system prompt (about 4.3k per call, visible in every small call).

## Run4: batched validation, measured against run3 (10 Dec 2026)

`runs/kgbench/curated_fixture_b/run4/`, same fixture, same 22 reviewed candidate questions (`--keep-candidates`) and the same gold (the `qf_gold` stage was reused from run3 by cache key, 0 calls, so run4 contains no gold-generation cost; run3's gold stage, 5 calls / 140,295 in / 85,626 out, is left out of the comparison below). Source: `run4/private/calls_log.json`, run3's two `calls_log.json` files. Every number is measured (new calls only; no replays in run4).

Change (prompt versions `prompts/v6/` keep the old blind_answer, compare_coverage and judge_gold): blind answers 5 questions per call (the papers are sent once per call), the first-pass coverage comparison and the closed-book comparison 5 per call, the first-pass gold judge 4 per call. Every item has an id; with `retries=0` a malformed item fails alone and is asked again by itself (this happened once: `compare.closed:Q20`). The blind call still sees only the papers and the question texts, never the gold. Closed-book answering was already batched (5 per call) in run3; the single-paper checks (4 calls) and the repair re-compare / re-judge (4 gold repairs) stay one question per call.

| validation stages (blind, closed_book, compare, judge, repair_gold) | run3 | run4 | change |
|---|---|---|---|
| calls (new) | 107 | 52 | -51% |
| new input tokens | 981,405 | 454,360 | -54% |
| new output tokens | 73,535 | 54,518 | -26% |
| new tokens (in + out) | 1,054,940 | 508,878 | -52% |
| cost reported by the CLI (USD) | 0.2198 | 0.1117 | -49% |
| wall-clock seconds of the run | 197.9 (whole run3) | 98.2 | about -50% |

| stage | run3 calls | run3 new in | run3 new out | run4 calls | run4 new in | run4 new out |
|---|---|---|---|---|---|---|
| blind | 26 | 528,592 | 23,940 | 9 (5 batches + 4 single-paper checks) | 155,690 | 10,053 |
| closed_book | 5 | 22,789 | 4,545 | 5 | 22,782 | 4,128 |
| compare | 48 | 235,737 | 17,755 | 24 | 138,697 | 16,466 |
| judge | 24 | 165,198 | 23,013 | 10 (6 batches + 4 re-judges) | 106,657 | 18,923 |
| repair_gold | 4 | 29,089 | 4,282 | 4 | 30,534 | 4,948 |

Outcome on the same questions: 22 of 22 kept in both runs, no rejection, no review-queue item. Counts of the first comparison: required propositions covered `yes` 47 (run3) vs 48 (run4), `no` 2 vs 2, contradictions 0 vs 0. Flags on kept questions differ a little, which is run-to-run variation of Haiku judgements and not only an effect of batching (the single-paper `blind_answer` of run3 and the batched one differ in how often a question gets `blind_quotes_not_found`, 2 vs 1; `gold_repaired` 3 vs 4; `qualifications_incomplete` 5 vs 3; `cross_paper_inconclusive` 3 vs 2). I did not measure the answer quality of batched against unbatched blind answers beyond these counts. Risk to keep in mind: five questions share one call, so a question text can hint at the content that another one asks about; the prompt tells Haiku to answer each on its own.

Prompt caching of the shared paper text (measured, dropped): `llm.make_ask` calls `claude -p` with the whole prompt on stdin. A probe (3 calls, 21k-token prompt with the identical papers prefix and a different question at the end, `private` scratch folder) returned `cache_read_input_tokens` 649 / 649 / 649 and `cache_creation_input_tokens` 20,983 / 20,949 / 20,944. So only the CLI's own 649-token system prompt is served from the cache; the papers are written to the cache again in every call (the prefix is inside one content block, so a prefix match does not hit). In run4, 420,508 of the 454,360 new input tokens were cache writes and 33,748 cache reads. No saving exists to claim, so nothing was added to `llm.py`; batching (sending the papers once per 5 questions) is the working way to avoid repeating the paper text.

Not tested here: the candidate-question stage (`questions_from_papers.md`) was not rerun in run4. That prompt is unchanged since run3 (hash `efa2f13bf7`); its practice run is `run3_questions_practice/` (20 candidates, current prompt). The prompts changed for run4 (blind_answer, compare_coverage, judge_gold) were exercised in this run.

## Totals

|  | run2 | run3 |
|---|---|---|
| calls made in the run (new) | 97 | 112 |
| calls replayed from the reply cache (not paid) | 0 | 4 |
| new input tokens | 1071091 | 1121700 |
| new output tokens | 106051 | 159161 |
| new reasoning tokens (included in out) | 71211 | 112658 |
| new input tokens served from the API prompt cache | 62953 | 72688 |
| replayed input / output tokens (never counted as new) | 0 / 0 | 20959 / 1699 |
| retry calls (attempt > 0) | 0 | 1 |
| gold repair calls | 0 | 4 |
| cost in USD reported by the CLI (new calls) | not recorded in run2 | 0.2901 |
| wall-clock seconds | 103.3 | 197.9 |

## Fresh against fresh

- New tokens (in + out): run2 1,177,142; run3 1,280,861 (+9%). New input 1,071,091 -> 1,121,700 (+5%), new output 106,051 -> 159,161 (+50%), of which reasoning 71,211 -> 112,658.
- Run3 was almost entirely paid: its blind answers and closed-book answers had to be asked again because all 22 questions were reworded, and its gold/judge/compare prompts are new. Only 4 calls were replayed from the reply cache (20,959 in, 1,699 out, kept out of the new counts). The candidate-question call (run2: 26,328 in) was not repeated (`--keep-candidates`); counting it for run3 as well would make the totals +11% against run2.
- So the new design is NOT cheaper in total. It buys 7 more valid questions (15 kept in run2, 22 kept in run3, 20 released) with a similar number of input tokens and about 50% more output,, and it roughly doubled wall-clock time (more sequential steps: gold, then validation, then repair, then re-judge, then single-paper checks).

## Per stage

| stage | run2 calls | run2 new in | run2 new out | run3 calls (new / replayed) | run3 new in | run3 new out | run3 replayed in | run3 retry calls |
|---|---|---|---|---|---|---|---|---|
| blind | 24 | 529767 | 24073 | 26 / 0 | 528592 | 23940 | 0 | 0 |
| closed_book | 5 | 22303 | 4352 | 5 / 0 | 22789 | 4545 | 0 | 0 |
| compare | 39 | 190417 | 13404 | 48 / 3 | 235737 | 17755 | 14755 | 0 |
| gold | 6 | 152164 | 43730 | 5 / 0 | 140295 | 85626 | 0 | 1 |
| judge | 22 | 150112 | 18576 | 24 / 1 | 165198 | 23013 | 6204 | 0 |
| questions | 1 | 26328 | 1916 | 0 / 0 | 0 | 0 | 0 | 0 |
| repair_gold | 0 | 0 | 0 | 4 / 0 | 29089 | 4282 | 0 | 0 |
| TOTAL | 97 | 1071091 | 106051 | 112 / 4 | 1121700 | 159161 | 20959 | 1 |


## Per question (new tokens in + out; shared = batch calls: gold, closed_book)

| question | calls (new) | new in | new out | replayed in | retry calls |
|---|---|---|---|---|---|
| Q01 | 5 (5) | 44698 | 3198 | 0 | 0 |
| Q02 | 4 (4) | 38317 | 2257 | 0 | 0 |
| Q03 | 4 (4) | 37898 | 1238 | 0 | 0 |
| Q04 | 4 (4) | 38345 | 2206 | 0 | 0 |
| Q05 | 4 (4) | 38414 | 2856 | 0 | 0 |
| Q06 | 7 (5) | 44545 | 3472 | 11057 | 0 |
| Q07 | 4 (4) | 38393 | 2873 | 0 | 0 |
| Q08 | 7 (6) | 53286 | 3723 | 4933 | 0 |
| Q09 | 4 (4) | 38623 | 3117 | 0 | 0 |
| Q10 | 4 (4) | 38086 | 1371 | 0 | 0 |
| Q11 | 4 (4) | 37767 | 2229 | 0 | 0 |
| Q12 | 4 (4) | 38149 | 3053 | 0 | 0 |
| Q13 | 6 (6) | 56925 | 4708 | 0 | 0 |
| Q14 | 7 (6) | 55559 | 5645 | 4969 | 0 |
| Q15 | 6 (6) | 55335 | 6423 | 0 | 0 |
| Q16 | 6 (6) | 54586 | 3660 | 0 | 0 |
| Q17 | 4 (4) | 37745 | 2141 | 0 | 0 |
| Q18 | 4 (4) | 38333 | 1461 | 0 | 0 |
| Q19 | 6 (6) | 55939 | 4952 | 0 | 0 |
| Q20 | 4 (4) | 38636 | 2673 | 0 | 0 |
| Q21 | 4 (4) | 38936 | 3064 | 0 | 0 |
| Q22 | 4 (4) | 40101 | 2670 | 0 | 0 |
| shared | 10 (10) | 163084 | 90171 | 0 | 1 |

Per retained question (20 released, run3): 64,043 new tokens (in + out) on average. Run2: 78,476 per kept question (15 kept).

## What was measured about each saving idea

- Blind retry removed (a blind disagreement is a diagnostic): run2 made 2 retry blind calls (43,987 in) and 2 retry compares; run3 makes none. Blind calls: run2 24 (529,767 in), run3 26 (528,592 in; 22 full-corpus + 4 single-paper checks). Net: about the same input.
- Warm-up call so later calls reuse the cached paper prefix: tried in the earlier run3 (run3a; first gold batch alone, then the rest). Measured `new_cache_read` for gold was 3,245 of 134,770 input tokens (about 649 per call, the CLI system prompt only). The paper text was NOT served from the prompt cache (the CLI sends the whole prompt as one block, so only a full-prefix match hits), so the warm-up saved no tokens and only added latency; it was removed from the code (scheduling only; no prompt changed). New input served from the API cache over the whole run: run2 62,953 of 1,071,091; run3 72,688 of 1,121,700.
- Gold batch 4 -> 6 questions: gold calls 6 -> 5 (one of run3's is the retry of a malformed batch); gold new input 152,164 -> 140,295; output 43,730 -> 85,626 (the gold now also carries essential qualifications and optional context with evidence, and the question review with a rewrite).
- Judge input made compact (a paragraph already carried by an earlier passage is not sent again): measured input per first-pass judge call, run2 6,823 -> run3 6,850. No saving was measured: the judge now also receives the qualification and optional-context evidence, which cancels the deduplication.
- Gold repair: 4 calls, 29,089 in / 4,282 out, each re-judged and re-compared (compact inputs: only the cited sections of the cited papers).
- Batching of compare, judge and blind calls: done in run4, see the section at the top (measured). Closed-book answering was already batched at 5 questions per call.

## Notes

- run3 executed twice: attempt 1 stopped cleanly on the blind stage budget (400k, too low because all 22 questions were reworded and needed new blind answers); attempt 2 reused its paid replies. Both are included in the run3 numbers above. The final artifacts were then rebuilt once from the reply cache after a Python-only fix (quoted titles no longer count in the near-duplicate test): 0 new calls.
- An earlier run3 (before the question rewrite) is kept as `run3a_gold_semantics/` and is not part of these numbers; its gold stage measured `new_cache_read` 3,245 of 134,770 input tokens, which is the evidence for the warm-up statement above.
- Evidence ids (E###) in the ledger depend on thread order when repairs add evidence, so a replay can miss the cache for post-repair judge prompts (3 calls in the earlier run3 replay). Known nondeterminism in `add_refs`.
- Budgets: stage budgets and a collection budget (`Config.total_budget`, CLI `--total-budget`) are enforced on new tokens; attempt 1 of run3 stopped on its 400,000 blind budget (the failure was clean: failed manifest, no partial release); attempt 2 ran with a 2,500,000 collection budget and stage budgets of 100k-700k, none was hit.
- Parallel Haiku calls: 20 workers, as in run2.
