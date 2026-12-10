# kgbench simplification plan (9 Dec 2026, read-only planning; no code or prompt edited, no model call)

Goal: keep knowledge-guided generation, cut the production pipeline to five stages, reuse what works, Haiku only.
Paths: `kgbench/` = `services/paper-factory/src/paperfactory/kgbench/`; tests in `src/paperfactory/tests/kgbench/`.
Other agents are editing study.py, generate.py, audit.py, baseline.py, benchmark.py and prompts: step 0 waits for them.

## A. Current map (question-first path, `generate_collection(question_first=True)`)

Lines now: study 1135, annotations 751, benchmark 824, validation 665, papers 610, llm 444, generate 421, audit 350, baseline 225
(not on the path), CONTRACT.md 400; kgbench Python 5425; prompts (20 live files) 836; tests 4310 (21 files).
Calls: measured from `calls_log.json`; "est." = sum of measured stage parts, because no run has finished the whole path.

| stage | module | prompt (lines) | calls per run |
|---|---|---|---|
| plan | study.plan_study / migrate_plan | plan_study (50), add_promises (21, migration only) | 1 (measured, pilot A r1/r3) |
| knowledge | study._Build.start | generate_knowledge (69) | 1 |
| study review | study.review_study | review_study (40) | 1 full + 1 per round + 1 final; r3/r4/r5: 4/4/4 |
| study repair | study.ask_ops | repair_study (71) | 1 per round; r3/r4/r5: 3/3/4 |
| accept check | study.introduced, reduce_ops | review_study again (`study.compare`, `.part`) | r3: 4, r4: 2, r5: 1 |
| briefs, contracts | papers.build_brief, study.contract | none (Python) | 0 |
| papers | papers.generate_papers | write_paper (34) | 3 (+ retries) |
| ledger | annotations.annotate | verify_paper (30), check_support (22), classify_claims (46), repair_passages (36) | pilot B r1: 10+10+10 +7 repair = 37 of 49 total; pilot A r1: 9+11+8+6 = 34 of 41 |
| questions | benchmark.generate_questions_qf | questions_from_papers (62) | 1 |
| gold | benchmark.generate_gold_qf (+ repair_gold_qf) | gold_from_passages (49), repair_gold (29) | ceil(28/6) = 5 (+ up to 4 repairs) |
| validation | validation.validate_benchmark | blind_answer (25), compare_coverage (26), judge_gold (25), closed_book (17) | fixture run4: blind 9, closed-book 5, compare 24, judge 10 = 48 (+4 gold repair) |
| select, audit, export | benchmark.select, audit.audit, generate._write_outputs | none | 0 |

Total est. for a 3-paper run: about 1+1+9+3+10+3+37+1+5+52 = 120 calls; pilot B r1 reached the ledger with 49 calls and
585k new tokens, then failed. Study stage alone (failed, no output): 9 to 12 calls, 136k to 174k input tokens, 182 to 287 s.
Dead on this path but loaded: classify/verify/support ledger products (only the repaired text and a pass/fail are used, see C),
`generate_questions`, `generate_gold`, `blind_answer_retry` (unused), `v1`..`v10` prompt folders (48 files, never loaded).

Failed pilots (`runs/kgbench/`): pilot_b r3/r4/r5 all die in the study repair loop on `contribution_absent` (r3: 7 of 11 issue keys;
r4: 9 of 10; r5: 7 of 9), many first "discovered" by the scoped re-review, which judged a paper it barely showed
(G1a). Same issue key flips open/resolved/reintroduced between rounds (r3 PaperC.conceptual: open, resolved x3, reintroduced).
Pilot A r3 died at `KeyError: 'target'` after repair ops of 2 items (a relation written `{"kind","to"}`), 3 calls, 46k tokens.
All 6 blocking issues left in r5 are `contribution_absent`: the reviewer disagreeing with itself about requirements Python derived from a fixed promise-kind table.

## B. Stage 1: one compact world, one complete review, one repair

Merge `plan_study`, `add_promises`, `generate_knowledge` into ONE call `generate_world` (idea, options, n_papers in; world out).
World JSON = today's study JSON (entities, designs, propositions, measurements, papers, links) plus per paper `promised`:
free-text contributions that come from the idea: `[{"what": str, "delivered_by": [K ids]}]`. No promise-kind enum.
Contents: objectives and research questions, contributions, methods/designs, findings, definitions/distinctions, interpretations,
limitations, cross-paper relations (links, AttributedClaims with fidelity, relations across papers), measurements only if a design
needs numbers. The prompt names no counts, no required rival hypotheses, no required narrative; the existing ontology file stays the
single vocabulary (`vocab_values`). Python adds ids, copies papers/links, computes `derived`, builds `study.ttl`.

Then ONE `review_world` call on the whole world (no scope, effort low) and, only if it lists issues, ONE `repair_world` call that gets
the world and ALL issues and returns ops (existing `apply_ops`). After the repair: Python checks only. Review kinds shrink to
`conflict_unexplained`, `status_unsupported`, `measurement_mismatch`, `attribution_mismatch`, `promise_undelivered`
(a promise whose `delivered_by` items do not deliver it). Issues left after the repair are written to the manifest and handed to
stage 3 (which checks the text against the world anyway); only Python schema failures stop the stage. No re-review, so no oscillation.

| item | decision | reason |
|---|---|---|
| plan_study.md, add_promises.md, `plan_study`, `migrate_plan`, `check_plan`, `PROMISES`, `check_promises` | delete; merged into `generate_world` + `finalize` | the plan only fed knowledge generation |
| `study.contract`, `requirements`, `_check_contracts`, kind witness tables | delete | replaced by free-text `promised` + `delivered_by` ids (Python checks ids exist and belong to the paper) |
| `_Build` loop, `accept`, `introduced`, `fallback`, `reduce_ops`, `touched_ids`, `align`, `merge_issues`, `issue_key`, `make_issue` keys, `issues.json`, `best.json`, `study_repair/vN.json`, `review_items(scope)`, `scope` in `assess` | delete | the scoped re-review and acceptance machinery caused G1a/E1/E2/E7/E8/E23 |
| `apply_ops`, `_upsert`, `_remove`, `dependents`, `finalize`, `_fill`, `compute_derived`, `validate_study` (ids, vocab, AttributedClaim rules, leaks, plan unchanged), `to_ttl`, `vocab_values`, ontology | keep | working, deterministic; drop only the 4-20 proposition bound (keep a technical cap of 40 per paper) and kind-specific checks |
| `review_study.md` -> `review_world.md`, `repair_study.md` -> `repair_world.md`, `generate_knowledge.md` -> `generate_world.md` | rewrite in place (new text, same names kept in `STAGE_PROMPTS`) | prompt-writing rules: practice run before any test run |
| `papers.build_brief(s)` | keep, read `promised` instead of the contract | Python only, no call |
| `repair_study` ops format `{"op":"upsert"|"remove"|"set_contribution"}` | keep; add a tolerant `relations` normaliser in `_upsert` (`kind/to` -> `rel/target`) or a `schema` issue | Pilot A KeyError (E3) |

Study-side calls fall from 9-12 (failed) to 2-3; this is the only stage that never succeeded on a fresh idea.
## C. Stage 3: material integrity verification

Replace `verify_paper` + `check_support` + `classify_claims` (about 30 calls per run) by ONE call per paper, `check_paper_integrity`
(effort low): input = numbered paper (passage ids from `papers.passages`), the world's items for that paper (statements, designs,
measurements, `promised`), the passages of cited papers that its AttributedClaims are about, and `_policy.md`. Output = issues,
each `{kind, passages:[ids], detail}` with kind in:
`contradiction` (with the world or inside the paper), `invented_finding`, `unsupported_conclusion`, `missing_contribution` (a `promised` item not in the text),
`invalid_scope`, `wrong_attribution` (the paper misdescribes a cited paper; judged against the cited passages), `chronology`, `numeric_inconsistency`.
Explanations, examples, background and supported synthesis are never issues (already the policy, kept verbatim).
Python does the rest before and without the model: `check_paper` (ids, tables, numbers from the allowed set, DOIs, length), `check_citations`
(titles, years, no later paper), chronology of years, table cell equality. Haiku only judges meaning.

Keep: `papers.repair_blocks` and `repair_passages` (localized paragraph repair, splice, remap, reject-if-worse), the removal fallback for
sentences of invented findings, `papers.passages/numbered/splice`. Rounds: 2 -> 1 repair round plus one re-check call restricted to
changed blocks. Expected calls: 3 papers x (1 check + about 1 repair + 1 re-check) = 6-9, down from 37 (pilot B r1) and 34 (pilot A r1).
Delete: `annotate`, `_Paper` class, `_verify`, `_support`, `classify_claims`, `planned_occurrences`, occurrence states, `build_ledger`,
`check_ledger` for occurrences, `verify_paper.md`, `check_support.md`, `classify_claims.md`; keep `check_citations` logic by moving it into
`papers.py`. Rename the remaining small module `integrity.py` (about 260 lines, from 751).

What the question-first path reads from the ledger today (verified in code): (1) `ann["papers"]`, the repaired texts; (2) pass or fail
(StageError); (3) `_counts` occurrence totals in the manifest, and the saved `integrity_ledger.json`. It reads NOTHING else: points for question
writing come from `benchmark.study_points(study)` (planned statements, "never as evidence"), evidence comes from `qf_ledger`
(passage refs the gold call picked, spans checked by code), audit's `check_ledger_spans`/`check_citations` read the qf ledger and the study.
So the ledger-first path (`generate_questions`, `generate_gold`, `verified_occurrences`, `fixed_verdict`, `question_pool`, `_check_gold`, `_finish`)
has no reader; the integrity result becomes `integrity.json = {paper: {issues, repaired, remaining}}` and `_counts` counts issues instead of occurrences.
## D. Stages 4 and 5

Keep as is: `generate_questions_qf` (questions_from_papers), batched `generate_gold_qf` (batch 6, evidence sets AND inside a set, OR between sets), the
`question_review` fields and `apply_revisions`, one `repair_gold_qf`, `rewrite_leak`/`question_leak`, `validate_benchmark` batching (blind 5, compare 5,
judge 4, closed book 5), one blind retry (use `blind_answer` with the retry text inside it, delete the unused `blind_answer_retry.md`),
`review_queue.json`, `select`, `check_public`, and the audit that runs at the end of `_write_outputs` (status `integrity_failed`; fix E5 stays).
Add:
1. `acceptable_alternatives: [{"answer": str, "evidence_sets": [...]}]` in the gold schema and in `gold_from_passages.md`; `compare_coverage.md` counts an answer
   that matches an alternative as covered and reports `contradicts_gold` only for a conflict with the cited passages. No cap on gold length.
2. Candidate states, in `validated.json`: `dropped` (shape), `no_gold`, `rejected` (reason), `queued` (review queue), `retained` (valid, not released:
   over the cap or flagged by judge flags), `released`. `public/questions.json` holds only `released`; `private/candidates.json` keeps every state with its reason.
3. `select` ranks flagged questions last (P2-9); named judge flags (`unambiguous`, `gold_supported_by_passages`, `qualifications_needed_kept`) send a question to
   the queue as `queued`, not to release (P1-9/P2-2). Closed-book coverage stays a flag and a ranking signal (no auto-reject).
Delete the old-branch bits of `validation._validate_one` and `gold_problems` (`validation.py:362-365`, `benchmark.py:263-264, 302-305`).

## E. Findings triage (all 65 rows of `reviews/final_consolidated_review.md`)

Labels: fixed / eliminated (by simplification) / minimal fix (still needed) / deferred (limitation) / rejected (unjustified constraint).
| id | label | one-line reason |
|---|---|---|
| G1a=E1 | eliminated | scoped re-review loop is deleted; one whole-world review |
| G1b | eliminated | repair sees the whole world and every issue in one ops call; verified by the experiment |
| P0-1 | minimal fix | no new code: the fresh collection in section G |
| E2 | eliminated | no resolved-state ledger or oscillation logic left |
| E3=KeyError | fixed | study agent; `finalize` fill-in stays and is the only schema guard |
| E5=P1-7 | fixed | audit already called at end of `_write_outputs`; status becomes integrity_failed |
| P1-6 | fixed | baseline agent; baseline is not on the production path |
| G2 | minimal fix | one practice run of the new integrity prompt before any test run |
| G3 | minimal fix | non-word ids (ent_01) and `check_public` on this run's real ids |
| G4 | eliminated | no promise-kind witness table; promises are free text |
| G5=E19 | eliminated | old ledger-first branch deleted, question-first is the only path; write CONTRACT 6b |
| G6 | minimal fix | delete `VAGUE_REFERENT` modifier list and fixture words in prompts; no replacement regex |
| E4 | minimal fix | commit `kgbench/`; code hash into the manifest and `stage_key` |
| E6 | minimal fix | one real end-to-end run (section G) plus one wiring test |
| P1-1 | minimal fix | gold lists what the question asks; caveats optional; add `acceptable_alternatives` (no length limit) |
| P1-2 | rejected | restricting what the writer may restate is a summary restriction; only measure it with `_single_paper_check` |
| P1-3=G14 | rejected | closed-book coverage stays a flag and a ranking signal, never an auto-reject |
| P1-4 | minimal fix | world review kind `unsupported_status`, plus drop gold sets whose items contradict (judge flag) |
| P1-5=G10 | rejected | mandatory inaccurate citations; only the user option `citation_errors` plants them |
| P1-8 | deferred | alternatives come from Haiku `acceptable_alternatives`; code-found restatements wait |
| P1-9 | minimal fix | named judge flags route to the existing review queue instead of release |
| E10 | fixed | integrity agent; ids stay stable on replay |
| X1 | fixed | integrity agent re-exports fixture A |
| E9 | fixed | study agent; attempt number goes into the retry text (llm.py, stays) |
| E15 | minimal fix | write the full ledger privately; prune only the public copy |
| G7 | eliminated | promise kinds are gone, so there is nothing to define in five places |
| G8 | deferred | cross-paper derived numbers wait; measurements only when the idea needs them |
| G9 | minimal fix | world prompt asks for design facts (sizes, groups) as allowed numbers where a design has them |
| G11 | minimal fix | new prompts use illustrations from unrelated fields; practice run first |
| G12 | minimal fix | year check only beside a collection title (`papers.check_citations`) |
| G13 | deferred | whole corpus in one prompt stays; documented limit (about 20 papers) |
| G15 | eliminated | free-text role no longer becomes a blocking verdict requirement |
| E7 | eliminated | no resumed repair loop or per-invocation issue ledger |
| E8 | eliminated | no `best.json` resume; stage cache is the only resume |
| E11 | minimal fix | code hash in `stage_key` (same change as E4) |
| E12 | minimal fix | tests for `--fixture`, `--keep-candidates` (`generate_downstream` stays) |
| E13 | minimal fix | exact model-id compare in `llm.py`; small |
| E14 | deferred | cost accounting only; does not change released data |
| E16 | minimal fix | say in AGENTS.md and CONTRACT.md that support is judged by Haiku |
| E17 | eliminated | the tests that pinned the deleted loop go with it |
| E18 | deferred | prompt hash is stored; full prompt text per attempt can wait |
| P2-1 | minimal fix | same `acceptable_alternatives` field as P1-1 |
| P2-2 | minimal fix | same flag routing as P1-9 |
| P2-3 | deferred | cross-check against all matching passages is a new feature |
| P2-4 | deferred | weak signal, small n; re-measure on the larger run |
| P2-5 | rejected | requiring confident-yes or refuted outcomes is a new fixed research shape |
| P2-6 | deferred | watch in the experiment; no rule |
| P2-8 | minimal fix | `min_papers` derived by code from evidence sets only; drop the separate cross-paper field |
| P2-9 | minimal fix | `select` ranks flagged questions last |
| B1 | fixed | done; re-check on the larger run |
| G16 | deferred | one link per pair stays |
| G17 | eliminated | new world prompt asks status only for claim types |
| G18 | minimal fix | three small world fixtures (replication, conceptual, survey) for the new validator |
| G19 | deferred | MIN_WORDS, plan dates stay; the 4-20 proposition bound is removed |
| G20 | deferred | writer texture; no restriction of paper summaries |
| E20 | minimal fix | rewrite CONTRACT.md and README with the five stages |
| E21 | eliminated | dead code goes with the deletions |
| E22 | deferred | atomic writes; hygiene |
| E23 | eliminated | issue identity machinery is deleted |
| E24 | eliminated | one check call per paper and block-level repair remove the avoidable calls |
| E25 | deferred | baseline only |
| P3-1 | deferred | monitor |
| P3-2 | deferred | no rule for table rows; leave to the question |
| P3-3 | deferred | dedup by proposition set is cosmetic |
| P3-4 | deferred | table formatting |
Counts: minimal fix 23, deferred 17, eliminated 14, fixed 7, rejected 4 (= 65).
Rejected as a class, as the user asked: mandatory inaccurate citations (P1-5), closed-book coverage as auto-reject (P1-3), gold length limits (inside P1-1),
new topic regexes (G6 is solved by deleting the fixture word list, not by a new one), restricting paper summaries (P1-2, G20), any new fixed research shape (P2-5).
## F. Implementation order (each step ends green on `uv run pytest -q src/paperfactory/tests/kgbench`)

0. Wait for the study, integrity and baseline agents to report; commit `kgbench/` and tests (E4). Add code hash to the manifest and `stage_key`. Tests: manifest holds hash.
1. Delete the ledger-first path (`generate_questions`, `generate_gold`, branches, `STAGE_PROMPTS` entries, `generate.py:204-218`), make question-first the only path, delete dead code
   (E21 list, `v1`..`v10`, `blind_answer_retry`, `AGREEMENT`, `REQ_KINDS`, `_to_template`). Tests that move or die: `test_benchmark.py` (old-path cases, about 100 lines), `bench_fixtures.py` ledger parts, `test_generate.py` non-question-first cases. About -450 lines.
2. Stage 3: write `check_paper_integrity.md` and `integrity.py`; remove `annotations.py`; `generate.py` "ledger" stage becomes "integrity". Practice run on the existing pilot B papers (stage cache) and read every flagged passage (G2).
   Tests: replace `test_annotations.py` (233), `ann_fakes.py` (128) with a 100-line `test_integrity.py` (fake ask; invalid ids dropped; repair accepted only if it adds no `check_paper` failure). About -520, +200 (incl. prompt).
3. Stage 1: add `generate_world`, `review_world`, `repair_world` prompts, `promised` field and `finalize`; delete plan, contract, loop, `reduce_ops`, issue machinery. Tolerant `relations` shape in `_upsert`. Practice run (study stage only, about 60k tokens) on the legal idea.
   Tests that die: `test_study_repair_recorded.py` (214), `test_study_partial_repair.py` (203), `test_study_scoped_review_context.py` (65), `test_failed_pilot.py` (214, rewrite as one 40-line KeyError case), `v2_studies.py` (117) and `study_fixtures.py` shrink, about 200 lines of `test_study.py` and 150 of `test_policy_regressions.py`. New: `test_world.py` (about 150: id checks, `promised` ids, tolerant relations, one repair, three fixtures replication/conceptual/survey for G18).
4. Stage 4 and 5 additions: `acceptable_alternatives`, candidate states, flag routing, `select` ranking; delete `VAGUE_REFERENT` modifier list (G6). Practice run on `curated_fixture_b` papers (`--fixture`, `--keep-candidates` stay).
5. Small fixes: G3 non-word ids (`ent_01`), `check_public` on real ids; G12 year check beside collection titles; E13 exact model id; E15 full ledger private; E16 doc line; CONTRACT.md and README rewritten for five stages (E20).
Estimated lines: Python 5425 -> about 4000 (-1450 removed, +100 new in study/integrity/benchmark/validation); prompts 836 -> about 590 (-460 removed, +210 new); tests 4310 -> about 3750 (-1000, +450). Net about -2,200 lines across code, prompts and tests.
Prompt rule: every prompt above gets a practice run before any test run (AGENTS.md); no test or held-out idea is touched.

## G. Experiment

One fresh automatic collection, new output folder (no reuse of old stage cache), development idea = the legal retrieval idea of pilot A (`runs/kgbench/pilot_a_legal_r3/private/idea.json`, options `{}`, 3 papers, 28 candidates, up to 20 questions). It is a development idea, already used in pilots.
Held-out and untouched (`reports/final/evaluation_protocol.md`): authorship verification, human relevance assessment disagreement, argument mining support, scientific reproducibility, temporal information needs; reserve R1 query performance prediction, R2 benchmark contamination, R3 citation context analysis. The search-intent taxonomy idea is also development; use it for a second run only if the first passes.
Token budget (new tokens, in+out): world 60k, papers 90k, integrity 150k, questions+gold 150k, validation 550k; total cap 1.0M (hard stop 1.2M; about 0.25 USD). A failed run is reported with its stage and cost, not re-run silently.
Before/after metrics, before = pilot A r1 and pilot B r1-r5 plus `curated_fixture_b/run4` for stages 4-5; after = the new run:
| metric | how |
|---|---|
| completion | stage reached; status ok / insufficient_questions / integrity_failed; questions released |
| coherence | world review issues before/after repair; integrity issues per paper before/after repair; audit result |
| question quality | share of questions passing the 8 `question_review` checks; leak and vague-referent counts; manual read of all released |
| gold correctness | judge `gold_supported_by_passages` rate; blind-answer agreement; manual check of 10 gold items against passages |
| genuine cross-paper reasoning | released questions whose `min_papers` >= 2 and `_single_paper_check` fails; target is a count, no threshold |
| calls, tokens, repair frequency | `calls_log.json` by stage; repairs per stage (ops accepted, paper blocks repaired, gold repairs) |
| lines of code | `wc -l` of kgbench, prompts and tests before and after |

## Summary (10 lines)
1. Five stages: world (1 gen + 1 review + 1 repair call), papers (unchanged), integrity (1 check per paper + local repair), questions+gold (unchanged), validation + audit (unchanged, plus alternatives, candidate states).
2. Calls per run: about 120 (est.) -> about 75 (world 3, papers 3, integrity 6-9, questions+gold 6-10, validation about 52).
3. Delete: plan stage, promise-kind contract, scoped re-review loop, `reduce_ops`, issue ledger, ledger-first question path, verify/support/classify prompts, old prompt folders.
4. Keep: ontology, `finalize`, `apply_ops`, `validate_study`, briefs, writer, `repair_blocks`, question-first gold with AND/OR, batching, review queue, audit gate.
5. Add: free-text `promised` contributions, `acceptable_alternatives`, candidate states (retained vs released), flag routing to the review queue.
6. LOC: Python about -1450/+100, prompts about -460/+210, tests about -1000/+450; net about -2,200.
7. Question-first path reads only the repaired paper texts and pass/fail from the old ledger: C shows the ledger-first path has no reader.
8. Triage: 65 rows = 23 minimal fix, 17 deferred, 14 eliminated, 7 fixed, 4 rejected.
9. Experiment: fresh legal-retrieval run (development idea), 1.0M token cap; no held-out idea used.
10. Risk: the single whole-world review may still be a noisy judge; its issues no longer block, but a bad world shows up as stage 3 failures.
