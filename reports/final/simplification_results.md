# kgbench simplification results (9 Dec 2026)

Implements `reviews/simplification_plan.md` with the correction that a material issue the single repair does not resolve
stops the run. Code: `services/paper-factory`, branch `webis-papers`, commits `761fb87` and the follow-up commit named in
the final message (base `fb1deec`). Model `claude-haiku-5-5` only. Tests: `uv run pytest src/paperfactory/tests/kgbench -q`
197 passed; `uv run ruff check src/paperfactory/kgbench` clean.

**Headline.** The new pipeline reaches stage 3 on a fresh idea, where all 8 earlier automatic attempts died in the study
stage. The experiment did NOT complete: it stopped at stage 3 (integrity) on PaperB, for a real reason found in the
artifacts (section 3). Stages 4 and 5 were therefore not run on the new collection: no questions, gold, validation or audit
result exists for it, and nothing below claims otherwise.

## 1. What changed

- Stage 1 (`study.py`): `generate_world` (one call, replaces plan_study + add_promises + generate_knowledge), `review_world`
  (one call, complete world), `repair_world` (one call, world and all issues, ops incl. new `set_promised`). Papers carry
  free-text `promised` items with `delivered_by` ids (Python assigns ids `PaperA.C1`, checks the ids). No promise kinds, no
  fixed counts (technical cap 40 propositions per paper), no required shape. Python decides "resolved" (`changed_ids`:
  the repair added, removed or changed an item the issue names). An unresolved issue stops the run
  (`StageError("world")`); every issue and outcome is in `private/world_review.json`. Tolerant `{kind,to}` relations (E3).
- Stage 2: writer unchanged (`write_paper`).
- Stage 3 (`integrity.py`, replaces `annotations.py`): Python first (`papers.check_paper`, including `check_citations`
  chronology and the number check), then ONE `check_paper_integrity` call per paper, ONE local repair
  (`papers.repair_blocks`, prompt `repair_passages` adapted to the new kinds), ONE recheck of the changed paragraphs. Kinds:
  contradiction, invented_finding, unsupported_conclusion, missing_contribution, invalid_scope, wrong_attribution,
  numeric_inconsistency. An unresolved issue or a new one from the recheck stops the run; all in `private/integrity.json`.
- Stages 4 and 5 unchanged (question-first, AND/OR sets, one gold repair, batched validation, audit gate in
  `_write_outputs`). Ledger-first path, `--ledger-questions`, `blind_answer_retry` and the `plan` stage are gone;
  `plan.json` is no longer written (the baseline writes its own).
- Deleted: plan stage and promise kinds, `_Build`, `reduce_ops`, the issue ledger, scoped re-review, resume from
  `best.json`, `annotations.py`, 8 obsolete prompts, prompt folders `v1`..`v10` (git history keeps them). Old texts of the
  changed prompts are in `prompts/v12/` (generate_knowledge, review_study, repair_study, repair_passages).
- New prompts (practice-run before the test run, see 4): `generate_world`, `review_world`, `repair_world`,
  `check_paper_integrity`; `repair_passages` edited.
- Not done (judged not small / conflicts with "keep the current prompts"): `acceptable_alternatives`, candidate states and
  flag routing, the removal fallback of integrity (a second repair), G6 prompt edits, stage-key code hash.

## 2. Triage of the 65 review findings

Labels: fixed / eliminated / minimal fix / deferred / rejected.

| id | label | one line |
|---|---|---|
| G1a=E1 | eliminated | scoped re-review loop deleted; one whole-world review |
| G1b | eliminated | one repair sees the whole world and all issues; practice run repaired a promise in one call |
| P0-1 | minimal fix | fresh collection run; reached stage 3 of 5, not complete (section 3) |
| E2 | eliminated | no resolved-state ledger; resolution is a Python diff |
| E3 | fixed | tolerant relations in `_upsert`, test with the recorded shape |
| E5=P1-7 | fixed | audit gate kept in `_write_outputs`, status `integrity_failed`, tested |
| P1-6 | fixed | baseline unchanged, adapted to the new signatures (tests green) |
| G2 | minimal fix | practice run of the integrity prompt on pilot B papers (9 calls); flagged passages read |
| G3 | deferred | non-word ids not changed |
| G4 | eliminated | no promise-kind witness table |
| G5=E19 | eliminated | ledger-first path deleted; CONTRACT.md rewritten |
| G6 | deferred | prompt edits conflict with "keep the current prompts"; `VAGUE_REFERENT` untouched |
| E4 | minimal fix | kgbench committed; manifest code hash already existed; not in `stage_key` |
| E6 | minimal fix | wiring test with real world and integrity stages plus one real run |
| P1-1 | deferred | no `acceptable_alternatives` (not a small change) |
| P1-2 | rejected | restricting summaries is a new constraint |
| P1-3=G14 | rejected | closed-book coverage stays a flag |
| P1-4 | deferred | `status_unsupported` review kind exists; gold-contradiction routing not added |
| P1-5=G10 | rejected | no mandatory inaccurate citations |
| P1-8 | deferred | |
| P1-9 | deferred | flag routing to the review queue not added |
| E10 | fixed | canonical evidence ids (existing, tested) |
| X1 | fixed | re-export path tested |
| E9 | fixed | retry text carries the previous reply, so attempt 2 is never a replay |
| E15 | deferred | released ledger is still pruned |
| G7 | eliminated | promise kinds gone |
| G8 | deferred | |
| G9 | minimal fix | world prompt asks sizes and groups in design descriptions |
| G11 | minimal fix | new prompts use unrelated-field examples; a test bans development-domain words |
| G12 | deferred | `check_citations` unchanged |
| G13 | deferred | whole corpus in one prompt stays |
| G15 | eliminated | role is no longer a blocking verdict requirement |
| E7 | eliminated | no resumed repair loop |
| E8 | eliminated | no `best.json` |
| E11 | deferred | prompt versions in the key, code hash not |
| E12 | deferred | `--fixture` and `--keep-candidates` still untested |
| E13 | deferred | |
| E14 | deferred | |
| E16 | fixed | CONTRACT principle: support is judged by Haiku |
| E17 | eliminated | tests of the deleted loop deleted |
| E18 | deferred | |
| P2-1 | deferred | with P1-1 |
| P2-2 | deferred | |
| P2-3 | deferred | |
| P2-4 | deferred | |
| P2-5 | rejected | |
| P2-6 | deferred | |
| P2-8 | deferred | |
| P2-9 | deferred | `select` unchanged |
| B1 | fixed | batching kept as is |
| G16 | deferred | |
| G17 | minimal fix | world prompt rule 4 asks status for claims and findings |
| G18 | minimal fix | partial: experimental and conceptual world fixtures; no replication or survey fixture |
| G19 | minimal fix | 4-20 proposition bound replaced by a cap of 40; other constants deferred |
| G20 | deferred | |
| E20 | fixed | CONTRACT.md and README rewritten for five stages |
| E21 | eliminated | dead code deleted with the paths |
| E22 | deferred | |
| E23 | eliminated | |
| E24 | eliminated | one check per paper, block-level repair |
| E25 | deferred | |
| P3-1 .. P3-4 | deferred | |

## 3. Experiment: `runs/kgbench/simplified_legal_001`

Development idea of Pilot A (legal retrieval, options `{}`), 3 papers, 28 candidates, 20 questions, no cache from older
runs, cap 1.2M tokens (used 0.22M). No held-out idea touched. Practice runs (not counted below) used a different idea
(world, `simplified_practice_world_001`, 4 calls) and the pilot B papers (integrity, `simplified_practice_integrity_001`, 9 calls).

**Stages reached.** world ok, briefs ok, papers ok, integrity FAILED; questions, gold, validation, audit not reached.

**World review.** 0 issues (no repair). The practice world found 1 issue (promise_undelivered), resolved by the repair.

**Papers.**

| id | year | title | promised (delivered_by) |
|---|---|---|---|
| PaperA | 2022 | Where the Holding Lives: Annotating Localized Relevance in Court Opinions | C1 annotated corpus (X1, K08); C2 span-type scheme with boundary cases (K03, K02); C3 annotator agreement (K06) |
| PaperB | 2024 | Dilution at Document Scale: Dense Retrieval and Localized Legal Relevance | C1 document- vs passage-level comparison (X2, K14); C2 per-category gap analysis (K14, K16) |
| PaperC | 2025 | Why Pooled Embeddings Lose the Clause: Length or Formulaic Content | C1 test separating length from content dilution (X3, K26); C2 diagnostic account (K27, K30) |

The world has 3 designs, 9 measurements, 17 entities, 27 propositions (4 Result, 4 AttributedClaim, 3 Limitation, 2
Hypothesis, ...). All 7 promised items passed the Python `delivered_by` check. The integrity check reported no
`missing_contribution` for any paper (A: all 3 promised items stated; B and C: not rechecked beyond the first pass).

**Integrity.** 6 issues found: PaperA 4 (numeric_inconsistency, 2 x invented_finding, unsupported_conclusion), all
resolved by one repair and a clean recheck; PaperC 1 (contradiction between two paragraphs), repair edited one paragraph,
recheck clean; PaperB 1 (numeric_inconsistency in Table 1), not repairable.

**Failure and the one fix.**
1. First attempt failed on PaperB.i1 and PaperC.i1. PaperC.i1 was a defect in my new code: an issue naming two paragraphs
   counted as resolved only if BOTH changed, although fixing one fixes a contradiction. Minimal general fix: resolved when
   at least one named paragraph changed and the recheck does not report it again (regression test added). Resume from the
   saved stages cost 0 new calls (all replayed from the reply cache).
2. The resume failed again on PaperB.i1: same stage, same issue. Stopped, no second fix (rule). Evidence: the table in
   `public`-bound text is rendered by Python from the world; world design X2 declares baseline "passage-level dense
   retriever, holding-bearing queries", yet the same design also has procedural-history rows; Python's `derived` subtracts
   the holding-bearing baseline from every row, so the procedural-history row shows 0.580 - 0.670 = -0.090 and the
   baseline-subject row shows -0.060 (it is 0.610 - 0.670). The reviewer read this correctly. Cause: Haiku used the
   baseline `condition` as a category while `compute_derived` treats it as one reference row; `review_world` is told derived
   values are correct, so it passed (0 issues); the integrity issue sits in a Python-rendered table block, which paragraph
   repair cannot touch, so by the stop rule the run ends. Candidate fix (NOT applied, would need a rerun from the world stage):
   derive each row's difference from the baseline subject's row with the same condition and context (declared baseline row
   as fallback), and let `review_world` read the derived columns.
3. Noise note: the practice integrity run on pilot B papers found 7 plausible issues, all resolved, and then 1 new
   unsupported_conclusion in the recheck that stopped it; the stop rule is strict by design.

**Cost.** First attempt: 12 new calls (world 2, papers 5 = 3 writes + 2 repairs, integrity 5 = 3 checks + 2 rechecks),
138,824 input (incl. cache) + 78,384 output = 217,208 tokens, USD 0.065, 353 s. Resume: 0 new calls, 7 replayed.
Practice runs: world 4 calls / 82k tokens; integrity 9 calls / 130k tokens.

**Example questions with gold and evidence:** none, stages 4-5 not reached. Validation and audit: not run.

## 4. Before / after

| metric | before | after |
|---|---|---|
| Python lines (`kgbench/*.py`, wc -l) | 5453 | 4168 |
| prompts, live files / lines | 20 files / 837 | 16 files / 586 (all prompt files incl. history 2833 -> 938) |
| tests (lines / count) | 4366 / 285 | 2888 / 197 |
| docs (CONTRACT, README, REFERENCES) | 527 | 323 |
| LLM call types on the production path | 17 (+3 dead on the ledger-first path) | 13 (generate_world, review_world, repair_world, write_paper, check_paper_integrity, repair_passages, questions_from_papers, gold_from_passages, repair_gold, blind_answer, compare_coverage, judge_gold, closed_book) |
| calls, study stage (new) | 9-12 per failed run (r3-r5: 4+3+2..4) | 2 (generate + review; +1 repair when issues) |
| calls, papers + integrity (new) | pilot B r1: 49 total through the ledger, ledger 37 | 10 (5 write/repair + 5 check/recheck); no ledger calls |
| tokens (new) | pilot B r1: 585k through the ledger, then failed | 217k through integrity |
| replayed calls | not recorded per stage | 7 on resume, 0 new |
| repair frequency | study: 3-4 repair rounds per run, every run | world 0 of 1 (legal), 1 of 1 (practice); paper repairs 2 of 3 papers (1 round each) |
| completion | 0 of 8 automatic runs passed the study stage | stage 3 of 5 reached; not complete |

## 5. Run 002: `runs/kgbench/simplified_legal_002` (after the derived-value fix)

Same development idea and command as 001 (`--papers 3 --questions 20 --candidates 28 --workers 20`), fresh directory, fresh
start from the world stage, no cache from other runs. Model `claude-haiku-5-5`.

**The fix** (commit `c487995`, `kgbench/study.py` `_base_row` / `compute_derived`, lines 185-206): each row's difference is
taken against the row of the declared baseline subject with the SAME condition (same design, measure, context); a row with
no such baseline row gets no difference (shown as "–"). Regression test
`test_recorded_legal_paperb_derived_values_use_the_same_condition_baseline` (+ one for the empty case) uses the recorded
world of run 001 (`tests/kgbench/fixtures/simplified_legal_001_world.json`): the old code gave -0.090, now -0.030.
Tests: 551 passed (full suite), 199 in `tests/kgbench`; ruff clean.

**Stages reached.** All five: world, briefs, papers, integrity, questions/gold/validation, release; status `ok`.
The first process stopped in the judge stage with `collection token budget exceeded: 1017866 > 1000000` (my cap, not a
defect: the stage that overran was the last one). I resumed once from the saved stages with `--total-budget 1200000`; no code
change, no extra layer. PaperB's Table 1 now shows the same-condition differences (0.390 localized, 0.020 diffuse).

**Papers.**

| id | year | title | promised (delivered_by) |
|---|---|---|---|
| PaperA | 2024 | Where the Relevant Clause Hides: Span Annotation of Localized Relevance in Court Opinions | C1 working definition of localized relevance (K01); C2 localized vs diffuse distinction (K02); C3 measured share of relevant text (X1, K03) |
| PaperB | 2025 | Pooling Away the Clause: Document-Level Dense Retrieval on Localized Legal Queries | C1 document- vs passage-level comparison (X2, K11, K12); C2 explanation of the gap as averaging over irrelevant text (K13) |
| PaperC | 2026 | Routing Legal Queries to Their Clauses: A Chunk-Aware Scheme for Localized Relevance | C1 anchored vs scattered distinction (K16); C2 chunk-aware indexing scheme measured on both (X3, K18, K19) |

World: 3 designs, 10 measurements, 12 entities, 25 propositions. All 7 promised items passed the `delivered_by` check and no
integrity check reported `missing_contribution`, so all promised contributions were delivered in the text.

**Integrity.** World review: 1 issue (K04 said "moderate" agreement for kappa 0.71), resolved by one repair. Paper checks: 3
issues, all resolved by one local repair with a clean recheck: PaperB invalid_scope (a claim that localized queries are common
generalised beyond one court system; block B32 edited); PaperC unsupported_conclusion (separate problems claimed from a 19-query
subset) and contradiction (no score uses two windows vs hybrid score over the whole document); blocks B03, B17, B33, B42
edited. PaperA: none. No numeric_inconsistency this time. Final status: `integrity: pass`.

**Questions.** 28 candidates: 20 kept by validation, 5 rejected (no_valid_gold 3, gold_ambiguous 2; plus blind_contradicts_gold,
gold_not_releasable, gold_unsupported, counted in the validation report), 3 in the review queue (Q12 and two more).
Released: 19 (Q24 kept but not released). Kept by category: factual 4, methodology 4, explanation 3, scope_limitations 2,
contradiction_uncertainty 2, claim_verification 2, conceptual 1, synthesis 1. Flags on kept: gold_repaired 7, blind_incomplete 5,
blind_partial_coverage 5, synthesis_single_paper 1. Two claim_verification questions (Q22, Q23) carry verdict
insufficient_support.

**Three example questions** (all numbers are in the passages, none computed by the model).

1. Q07 (factual, PaperB). "What recall at 10 do whole-document dense vectors reach on legal queries whose relevant text is
   confined to a short span, compared with passage-level max pooling?"
   - Required AP1: whole-document recall at 10 of 0.42 vs 0.81 for passage-level max pooling on localized queries. Evidence (either set):
     E053 "The document-level dense retriever reached recall at 10 of 0.42 on the 74 localized queries, while the passage-level
     max-pooling retriever reached 0.81." or E079 "On localized queries the document-level retriever reached recall at 10 of 0.42,
     against 0.81 for passage-level max pooling."
   - Essential qualification: figures come from 74 localized queries in one set, descriptive not general. Evidence E050 "The
     evaluation covers the 120 queries from the annotated set, of which 74 are localized and 46 are diffuse." + E051 "Because the
     category sizes are modest, the results should be read as a descriptive comparison on this set rather than as precise
     estimates for legal retrieval in general."

2. Q04 (scope_limitations, PaperA). "How far can median coverage of relevant text in court opinions be generalized across
   jurisdictions, and what factors limit that generalization?"
   - Required AP1: the four percent median may not transfer; no second court system to test. Evidence E024 "The annotation covers
     one court system, and the coverage figure may not transfer to other jurisdictions." + E026 "An opinion from a different system
     could place its relevant material in a different pattern, so the four percent median should be understood as a property of the
     annotated corpus rather than a general constant of legal writing." + E027 "The study cannot say how much of the difference would
     appear across systems, because it contains no second system to compare against."
   - Required AP2: court systems differ in how they write, lengthen, structure and cite opinions. Evidence E025 "Court systems
     differ in how they write opinions, how long opinions run, how they structure reasoning, and how they cite authority."
   - Essential qualifications: none. Unjustified: "The four percent median is a general constant of legal writing that holds across courts."

3. Q10 (contradiction_uncertainty, PaperB). "Does the recall advantage of passage-level max pooling over whole-document vectors for
   short-span legal queries depend on which embedding model is used?"
   - Required AP1: advantage measured under one model, 0.42 vs 0.81. Evidence E055 "This is the answer our evaluation gives to the
     research question about localized relevance: on localized queries, the document-level representation loses relevance relative
     to passage-level max pooling, under one embedding model." or E053 (as above) + E047 "Both systems use one embedding model, and
     neither was fine-tuned on legal text."
   - Required AP2: no second model tested, so dependence is not measured. Evidence E072 "The study used one embedding model without
     fine-tuning on legal text, so the size of the gap may differ for other models."
   - Essential qualification: the dependence question stays open, not answered "no". Evidence E069 "It goes somewhat beyond the
     evidence, because the study used one embedding model and therefore cannot separate a limitation of the representation from a
     limitation of that particular model."
   - Unjustified: "The passage-level advantage is independent of the embedding model."

**Audit** (`python -m paperfactory.kgbench.audit runs/kgbench/simplified_legal_002 --md`): PASS on all 7 checks (public_clean,
private_complete, ledger_spans, gold_sets, synthetic_labels, release_rules, citation_integrity). The `--md` flag needs a path
argument; the markdown went to `private/audit.md`.

**Cost.** First process (world to part of judge): 47 new calls, 1,017,866 new tokens (world 80k, papers 97k, integrity 80k,
questions 34k, gold 425k, closed_book 27k, blind 111k, compare 41k, judge 123k); cost not recorded separately (about USD 0.22 at
the resume's rate per token). Resume: 68 calls in the manifest, 46 new (293,372 in incl. 263,426 cache write, 35,904 out, 23,777
thinking), 22 replayed (260,841 in / 40,896 out), 2 failed attempts, 1 retry, 279 s, USD 0.071. Total new tokens about 1.35M, so the
1.2M hard stop was passed in total: the resume's budget counter started at zero and it re-ran compare (25 calls) and repair_gold
(10 calls) after the judge stage failed. This overrun is the main cost finding; the gold stage (425k, 9 calls) is the largest item.
