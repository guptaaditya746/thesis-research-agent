# Consolidated status: knowledge-guided benchmark generator (kgbench)

Written 2026-12-09. Merges the six `reports/final/*.md` files, the curated-fixture run reports, `kgbench/REFERENCES.md` and the latest Pilot B findings. Haiku (`claude-haiku-5-5`) only. All "curated fixture" numbers are MANUALLY CURATED integration-test output (papers human-approved), not automatically generated collections. No automatic collection has produced a released question set yet.

## 1. Summary and the 14 questions

The question and gold machinery works on the curated fixture: run3/run4 keep 22 of 22 candidate questions (run2: 15 of 22) at about 0.11 USD per validation pass after batching. The automatic part (idea -> study -> papers) does not yet work end to end: Pilot B failed in the study stage three times (r3, r4, r5), Pilot A crashed once (fix landed, not rerun). Nothing was run on the five frozen held-out ideas, there is no matched baseline comparison, and no Fable review has happened.

| # | Question | Answer and evidence |
|---|---|---|
| 1 | Can the system complete an automatic collection? | no: Pilot B failed at study in r3, r4, r5 (612,291 tokens); Pilot A crashed, not rerun; only curated fixtures reach questions |
| 2 | Can it generate substantially different research designs? | not yet measured: no automatic run got past the study stage; 0 of 5 held-out ideas run |
| 3 | Are papers coherent and natural? | partly: baseline practice papers read fluent but break time order (2019 paper cites 2021, 2024); pipeline papers not generated automatically yet |
| 4 | Do papers fulfil their intended contributions? | not yet measured: Pilot A's old study lacked the promised measurements (10 open issues); Pilot B stopped on contribution_absent reports |
| 5 | Are questions meaningful and predominantly semantic? | partly: 9 categories, plain factual capped at 20 percent, 22/22 reworded standalone; categories never validated, some keep presuppositions (Q06, Q07, Q14) |
| 6 | Are gold answers scientifically defensible? | partly: 22/22 kept in run3 and run4, but judged by Haiku only; no human spot check yet |
| 7 | Are supporting passages sufficient? | partly: ledger spans pass, but the gold_sets audit fails on all 5 runs (dangling refs, fixed in code); blind_partial_coverage on 14 of 20 in baseline practice |
| 8 | Are multi-paper questions genuinely multi-paper? | no (mostly): run3 only Q15 is "yes", 3 inconclusive, 15 single-paper; 3 citation questions need both papers to verify |
| 9 | Are difficult but valid questions rejected unfairly? | no evidence of it: run2 rejected 7, diagnosed as 0 verifier mistakes, 0 invalid questions; but this is my diagnosis, not an independent check |
| 10 | Has hardcoded scientific structure been eliminated? | not yet measured: no held-out or substitution check run (protocol section 3 defines it) |
| 11 | Does localized repair preserve valid work? | partly: per-op repair kept K16/K28/K35-K38 and reverted only K39/K40; but Pilot B scoped review reintroduced resolved issues (bug unfixed) |
| 12 | What is the actual cost per usable collection and question? | partly: curated run3 0.29 USD, 64,043 tokens per released question (run2 78,476); run4 validation 0.11 USD; no automatic collection cost, Pilot B wasted 612k tokens |
| 13 | Does knowledge-guided generation beat the simple baseline? | not yet measured: only a practice run (25 of 29 kept, 0.35 USD-eq.); matched comparison and Fable review not run |
| 14 | What limitations remain? | see section 9 (8 known gaps, plus the not-yet-run list) |

## 2. Pipeline changes made

| Area | Change |
|---|---|
| Gold semantics | Gold = `required_propositions` (each with evidence sets) plus `essential_qualifications` and `optional_context` (never scored), each with evidence |
| AND/OR evidence | Notation `(a AND b) OR (c)`: inner set needed together, alternatives each sufficient. Fixes run2 cases where citing-paper and cited-paper passages were wrongly given as OR (Q21) |
| Citation fidelity | Gold names citing and cited paper; both must be cited; verdicts supported / contradicted / insufficient_support |
| Blind policy | Blind answerer sees only papers and question texts, never the gold. Blind retry removed: a blind disagreement is a diagnostic |
| Review queue | After one gold repair, unresolved questions become `needs_review` (private, never released) |
| Cross-paper subset check | Single-paper test: is the answer still covered with one paper? Verdicts no / yes / inconclusive / not_applicable (citation questions need both papers to verify) |
| Question naturalness | Natural information-need prompt (old versions `prompts/v7`, `v9`); review checks `no_leak`, `gold_fits`; regold after rewrite; trigram leak check on every question (catches copied wording, misses paraphrased leaks like Q15); regex for vague document referents; near-paraphrase rule (same category, at least 2/3 of required propositions restated) replaced the token-overlap duplicate test (quoted titles no longer count) |
| Question-generation effort | Practice v2 -> v3 output tokens 149k -> 97k (80% were thinking tokens). Questions at low effort; gold at medium effort, because low effort thinned qualifications (1.58 -> 1.21 per question) |
| Cost accounting / budgets | Per stage and `Config.total_budget` (`--total-budget`) enforced on new tokens; replays counted separately; clean failed manifest on budget stop |
| Batching (run4) | Blind 5 questions per call, first-pass compare 5, closed-book 5, judge 4; items have ids; with `retries=0` a malformed item is asked again alone. Old prompts in `prompts/v6/` |
| Prompt caching | Probed through the CLI: papers are re-written to the cache every call (only 649 tokens of the CLI system prompt are read). No saving, dropped; warm-up call also removed |
| Per-op study repair | `study.reduce_ops`: a rejected repair is reduced op by op. r2 K39/K40 case reverted only K39/K40 and kept K16/K28/K35-K38 (regression test). `best.json` = latest accepted version |
| Crash fixes | Study repair: malformed relation shape (`KeyError 'target'`, Pilot A r3) now gives a shape check and a rejected round instead of a crash. Ledger pruning (`generate.py`) dropped evidence of `essential_qualifications` / `optional_context` (42 of 50 refs dangling in run3); fixed, old runs left as they are |
| Question-first wiring | `--question-first` for full runs (`generate.py`, shared `_question_first`) |
| Audit tool | `paperfactory.kgbench.audit`: deterministic, no model calls (public_clean, private_complete, ledger_spans, gold_sets, synthetic_labels, release_rules) |
| Baseline | `paperfactory.kgbench.baseline`: paper-first one-shot generator using the same validation code |
| Tests | 258 pass, ruff clean on kgbench |

## 3. Curated fixture results: run2 -> run3 -> run4

Same 22 candidate questions (all reworded in run3; run4 reuses run3's questions and gold by cache key).

| | run2 | run3 | run4 |
|---|---|---|---|
| kept / rejected / needs_review | 15 / 7 / 0 (1 review-queue item noted by the audit) | 22 / 0 / 0 | 22 / 0 / 0 |
| released | not stated | 20 (selection cap: non-guessable, category spread; Q07, Q18 kept but not released) | 20 (Q17, Q18 kept but not released) |
| gold repairs | 0 | 4 | 4 |
| required propositions covered `yes` / `no` | n/a | 47 / 2 | 48 / 2 |
| flags: gold_repaired / qualifications_incomplete / cross_paper_inconclusive | n/a | 3 / 5 / 3 | 4 / 3 / 2 |
| blind_quotes_not_found | n/a | 2 | 1 |

Run2 rejection causes (7; my diagnosis in the report, one primary cause each): incorrect gold 2 (Q06, Q22), incomplete evidence annotation 3 (Q13, Q15, Q17), too-strict gold 1 (Q14, `blind_disagrees`), wrong evidence-set construction 1 (Q21). Verifier mistakes 0, invalid questions 0. All 7 had a vague source referent in the wording. Run3 fixed all of them through the new gold semantics and rewording.

Run3 cross-paper verdicts (needed to answer): no 15, yes 1 (Q15), inconclusive 3 (Q13, Q16, Q19), not_applicable 3 (citation questions Q11, Q12, Q21; needed to verify = True). So most questions are single-paper; only Q15 is clearly multi-paper.

Cost of run3 against run2: new tokens +9% (1,280,861 vs 1,177,142), output +50%, wall time 103 s -> 198 s. The new design is not cheaper; it buys 7 more valid questions. Per retained question: 64,043 tokens (run3, 20 released) vs 78,476 (run2, 15 kept).
Caveat: run3 outcomes are Haiku judgements; the 22/22 pass is partly self-assessment. A rewritten question may still carry the original presupposition (Q06, Q07, Q14), and the category list was never validated (no inter-rater check; explanation / methodology / conceptual overlap).

## 4. Automatic pilots

| | Pilot B (taxonomy, 20 questions, 4M budget) | Pilot A (legal retrieval, 4M budget) |
|---|---|---|
| Runs | `runs/kgbench/pilot_b_taxonomy_r3`, `_r4`, `_r5` (r2 untouched) | `runs/kgbench/pilot_a_legal_r3` (r1, r2 kept) |
| Stage reached | study repair; failed in all three | study repair round 1; crashed `KeyError: 'target'` |
| New tokens | r3 238,499 (12 calls); r4 175,670 (9); r5 198,122 (9); total 612,291 of 4M | 46,409 (3 calls, about 0.011 USD) |
| Papers / ledger / questions / gold | not reached | not reached |
| Status of fix | proposed, NOT applied (user decision) | shape check landed; NOT rerun |

Pilot B per attempt: r3 round 1 ops fixed 5 starting issues but were rejected (`wrong_relation:K27,K38`; reduced ops `K40,K41` also rejected), round 2 accepted, round 3 rejected because PaperC.conceptual / .contribution "came back". r4: v0 had 1 issue, 2 after round 1, 7 after round 2, 3 left after round 3. r5 (from r4 v3): 2 -> 7 -> 6 issues.

Root cause (Pilot B): `study.py` `review_items` (~763-781). A scoped re-review sends only the touched items, but asks about every requirement of each touched paper. The reviewer sees 2-3 items and reports the paper's contributions "absent". Evidence: r4 full review v0 found 1 issue, the scoped review after round 2 found 7; r3 round 3 "reintroduced" already resolved items. Proposed fix (not applied): include all of the touched papers' items as context in scoped reviews.

Pilot A: the old study (31 propositions, 3 designs, 0 measurements) is truly invalid under the current contract (10 open issues: missing promised measurements). Crash cause: `repair_study` wrote relations as `{"kind","to"}` instead of `{"rel","target"}`; `dependents` (study.py:618) dereferenced the key before validation; only `ValueError` was caught (study.py:892). Contributing factor: `prompts/repair_study.md` has no example with a non-empty relation. Still open from the three proposals: prompt example (needs a practice run first) and `r.get("target")` in study.py:618, 700, 755, 1088.

## 5. Baseline practice run

Paper-first baseline on a neutral development idea (anonymous review credibility), `runs/kgbench/baseline_practice_001/`. Not part of any comparison.
- 474 s, 116 calls (115 new), cost reported 0.35 USD-equivalent; 3 papers (2.5k-3.0k words each).
- Questions: 29 candidates, 25 kept, 0 rejected, 4 review queue; public set 20. By need: 10 questions need 1 paper, 8 need 2, 2 need 3. Flags on kept: gold_repaired 11, blind_partial_coverage 14, qualifications_incomplete 9.
- Validation stages use about 70% of input tokens (shared code, not baseline-specific).
- Problems: (1) time order breaks (2019 paper cites 2021 and 2024 papers; link plan leaked into the earliest paper, also a question-leak risk); (2) no kept claim_verification, one synthesis question; (3) high gold repair and partial blind coverage; (4) short papers, low variety, shared facts repeated; (5) only 3 Contribution and 3 AttributedClaim propositions (no study file); (6) one failed `compare` call retried (infrastructure).

## 6. Costs (measured only; replays excluded)

| Run | Calls (new) | New in | New out | Cost (CLI) | Wall |
|---|---|---|---|---|---|
| curated run2 (whole) | 97 | 1,071,091 | 106,051 | not recorded | 103 s |
| curated run3 (whole, 2 executions) | 112 | 1,121,700 | 159,161 | 0.2901 USD | 198 s |
| run3 validation stages only | 107 | 981,405 | 73,535 | 0.2198 USD | |
| run4 validation stages only (gold reused, 0 calls) | 52 | 454,360 | 54,518 | 0.1117 USD | 98 s |
| baseline practice | 115 | about 1.03M (sum of stage table) | about 0.31M | 0.35 USD-eq. | 474 s |
| Pilot A r3 | 3 | 38,917 | 7,492 | about 0.011 USD | |
| Pilot B r3 + r4 + r5 | 30 | not split | not split | not recorded | total 612,291 tokens |

Run4 against run3 validation: calls -51%, new input -54%, output -26%, cost -49%, 22/22 kept in both. Risk: five questions share one blind call, so a question could hint at another; answer quality of batched vs single was not measured beyond flag counts. Run3 attempt 1 stopped cleanly on its 400k blind budget; attempt 2 used a 2.5M collection budget. Parallelism: 20 workers. Tokens include about 4.3k CLI system prompt per call; the CLI cost figure is a usage-equivalent report, not a bill. Candidate-question generation was not rerun in run4 (counting it would add about 11% to run3's total vs run2).

## 7. Audit and leakage results

`paperfactory.kgbench.audit`, deterministic. Covered: the 5 curated runs only (run2, run2_baseline, run3, run3a, run4). Automatic runs (`collection_001`, `pilot_*`) have no `public/questions.json`, so they are not audited.
- Pass everywhere: public_clean, private_complete, ledger_spans, synthetic_labels, release_rules.
- gold_sets FAIL everywhere: run3, run3a, run4 have gold `essential_qualifications` / `optional_context` citing evidence ids absent from the ledger (run3 has 42 offending entries shown plus more; the ledger pruning bug above); run2 and run2_baseline citation_fidelity gold (Q11, Q12) names no citing_paper / cited_paper. A fix is in code; old runs are not regenerated, so the audit will keep failing on them.
- Informational: 25-30 gold texts per run share a run of 12 or more words with a paper (expected); 2 kept questions not released per run3/run3a/run4 (selection cap).

## 8. Evaluation protocol (`evaluation_protocol.md`, fixed 2026-12-09 before any held-out run)

- Held-out ideas (frozen): 1 authorship verification, 2 human relevance assessment, 3 argument mining, 4 scientific reproducibility, 5 temporal information needs. Dev pilots: legal retrieval, search-intent taxonomy. Reserve: R1 query performance prediction, R2 benchmark contamination, R3 citation context analysis.
- Run order: 4 (replication) -> 3 (conceptual) -> 1 (controlled experiment) -> 2 -> 5, until the budget is spent. Failures are reported with stage and cost, never dropped; one re-run only for an infrastructure fault.
- No-tuning rule: a held-out idea used to fix a defect becomes a development example and is replaced by a reserve idea frozen first.
- Per-collection record with 12 fields (D/L/H); terminology-substitution check (adapted / partly / substitution).
- Baseline matched on ideas, model, paper count and length, question count, validation code, evidence ids. Outputs blinded and shuffled, scored 1-5 by a Fable-level reviewer (A1-A5 paper quality, B1-B6 benchmark quality; C1-C5 engineering reported separately). Descriptive only, no significance tests.
- Threshold: at least 12 retained questions (target about 20), plus no unresolved integrity problems, not a substitution, and a human gold spot check.
- Exception: the Fable reviewer is the only non-Haiku model, and never feeds back into generation.

## 9. Open problems and what has not been run

Known gaps
1. Pilot B scoped-review bug, unfixed (user decision): `services/paper-factory/src/paperfactory/kgbench/study.py` ~763-781. The 612k tokens spent bought no result.
2. Pilot A not rerun after the crash fix; prompt example and `r.get("target")` defences still missing (`prompts/repair_study.md`, study.py:618, 700, 755, 1088).
3. Audit gold_sets fails on all five old runs (dangling evidence refs; missing citing / cited paper in run2). Needs a fresh run to confirm the ledger fix.
4. Leak check catches copied wording only; paraphrased leaks (Q15) pass. No test for questions answerable from one paper's later cross-references (baseline practice shows time-order leakage).
5. Run3/run4 verdicts are Haiku judging Haiku; question categories unvalidated; rewrites keep some presuppositions (Q06, Q07, Q14); batching quality not measured.
6. Evidence ids depend on thread order when repairs add evidence, so replays can miss the cache (`add_refs` nondeterminism).
7. Question-first yield: only 1 of 22 curated questions truly needs several papers (Q15 "yes"); real multi-paper need is low.
8. REFERENCES.md open checks: MDBench and QASA full texts not read; ScholarQABench, EvidenceBench, SciFact data licences unverified (no data used; the repo rule is not to report licences). No code, prompt text or data from MDBench, EvidenceBench, QASA, ScholarQABench or SciFact is in kgbench; only concepts (knowledge-first generation, evidence sets, question depth mix, rubric-style required points, three-way claim verdicts).

Not run yet
- Any of the five held-out ideas (0 of 5); reserve ideas.
- Fresh ideas through the automatic pipeline to a released question set (neither pilot got past the study stage).
- Matched baseline comparison (only the practice run exists; `baseline_comparison.md` says the comparison is not written).
- Fable blinded reviews (rubric, terminology-substitution check); human gold spot check.
- Final documentation of the pipeline and the report text.

## Sources

- `reports/final/curated_fixture_comparison.md` (byte-identical to `runs/kgbench/curated_fixture_b/run3_comparison.md`)
- `runs/kgbench/curated_fixture_b/run2_report.md`
- `reports/final/cost_analysis.md`
- `reports/final/automatic_pilot_results.md`
- `reports/final/baseline_comparison.md`
- `reports/final/evaluation_protocol.md`
- `reports/final/leakage_audit.md`
- `services/paper-factory/src/paperfactory/kgbench/REFERENCES.md`
- Pilot B findings supplied in the task (not yet in any file); run folders `runs/kgbench/pilot_b_taxonomy_r3` to `_r5`
