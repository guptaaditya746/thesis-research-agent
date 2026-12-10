# kgbench final consolidated review

Date: 9 Dec 2026. Merges `final_generalization_audit.md` (G), `final_scientific_quality_audit.md` (P0-1, P1-x, P2-x, P3-x)
and `final_engineering_audit.md` (E). Read-only synthesis; no model calls. Paths in "evidence" are relative to
`services/paper-factory/src/paperfactory/kgbench/` (kgbench/) unless they start with `runs/`, `reports/` or `reviews/`.
"A" = `runs/kgbench/curated_fixture_b/run4`; "B" = `runs/kgbench/baseline_practice_001`. Merged ids use "=".

Status key: `open`; `in progress: <agent>`; `done`.

## 1. All findings (65 rows after merging)

### P0

| id | sev | defect | evidence | minimal general fix | status |
|---|---|---|---|---|---|
| G1a = E1 | P0 | Scoped re-review judges every requirement of a paper it barely showed; false "contribution_absent" become blockers; `introduced()` never blames the repair | study.py:759-780, 990-992; pilot_b r4 `study_repair/v2.json`; test_study_repair_recorded.py:79-84 | Show all items of a paper whose requirement is under review; change the pinning test | in progress: study agent |
| G1b | P0 | Pilot A: repair cannot add designs, measurements and Results for 3 papers in one ops call (0 measurements after repair) | `runs/kgbench/pilot_a_legal_r3/private/study_repair/v0.json`, `ops_1.json` | Repair in per-paper steps, or have knowledge generation emit measurements for every `measured` promise; practice run | open |
| P0-1 | P0 | No automatic knowledge-guided collection exists; A is hand-curated, A vs B differ in idea, path and curation, so no generator claim or A/B comparison is valid | `runs/kgbench/curated_fixture_b/input/README.md`; section 4 below | Finish one idea end to end (G1a, G1b, E6), then compare on equal ideas/paths | open |

### P1

| id | sev | defect | evidence | minimal general fix | status |
|---|---|---|---|---|---|
| E2 | P1 | Reviewer is not a steady judge (same study, different blockers); "resolved" = not re-reported; deleting an item "fixes" a missing requirement | study.py:1003-1004, 1032; r5 `ops_3.json`, `issues.json` | Measure agreement (N calls, one fixed study); refuse "resolved" when ops only remove items | in progress: study agent |
| E3 = Pilot A KeyError | P1 | Item with an omitted null field passes `validate_study`, then raises KeyError (round 0 unguarded; `to_ttl` after all paid stages) | study.py:449-490 vs 618-640, 699, 759-766, 1094-1108; study.py:907 | Fill missing optional keys in `finalize`/`_upsert`, or report a `schema` issue; 3 tests | in progress: study agent |
| E5 = P1-7 | P1 | Gold cites evidence absent from the released ledger; both finished runs FAIL `gold_sets`; manifest says `ok`; audit not part of the run | `audit.py` on A and B; generate.py:151-156, 285 | Re-export from cache; call `audit.audit()` at end of `_write_outputs`, non-ok status on failure | in progress: integrity agent |
| P1-6 | P1 | Baseline paper A (2019) cites 2021/2024 papers; 5 of 20 gold entries use that text; numbers inconsistent (0.81 vs +1.18/+1.61) | B `public/papers/paper_a.md` L5, L86-104; B `private/gold.json` | Hide later links from the earliest paper's writer; check citations against chronology | in progress: baseline agent |
| G2 | P1 | Ledger (integrity gate) never passed on Haiku papers (0 of 3); current policy prompts never run; 7 prompts changed without a practice run | fixture `run1/private/failure_details.json`; `prompts/_policy.md:14`; AGENTS.md:5-6 | One ledger-only practice run on the fixture with current prompts; read every flagged claim | open |
| G3 | P1 | Private-id guards reject ordinary terms (V1, N1, D1, P300, K40, E171) and can kill a run at `check_public` after spending tokens | study.py:95; papers.py:259-262; study.py:582-594; benchmark.py:90-92, 572; validation.py:480; generate.py:329 | Non-word ids (`ent_01`); `check_public` checks only this run's real ids | open |
| G4 | P1 | Plans that pass `check_plan` can never pass study: first paper promising `synthesis`; `conceptual` unmet by a proposed Method/Contribution | study.py:544-550, 540-543, 598, 1034-1041; `prompts/plan_study.md:17,21` | `check_plan` refuses `synthesis` without outgoing links; Method/Contribution counts for `conceptual` | open |
| G5 = E19 | P1 | Default path (ledger questions) never finished a run and can only ask about required, verified occurrences; `--question-first` off by default; "CONTRACT 6b" does not exist | generate.py:160, 204-218, 317-318; annotations.py:415; benchmark.py:417; CONTRACT.md 296-328 | Question-first default; remove old branch; write 6b | open |
| G6 | P1 | Question/gold stack tuned on one fixture: taxonomy words in prompts and in `VAGUE_REFERENT`; blacklist from 3 fixture candidates | benchmark.py:97-100, 569-571; `prompts/questions_from_papers.md:37,47`; `prompts/gold_from_passages.md:35-36`; curate.py:23-29 | See section 3 (tuning flag) | open |
| E4 | P1 | No code version for any run; `kgbench/` untracked; manifests hold prompt hashes only | git status of `services/paper-factory`; generate.py:60-69 | Commit `kgbench/` and tests; write git hash (or hash of `kgbench/*.py`) to manifest | open |
| E6 | P1 | Automatic path never run end to end; question-first hand-over tested only with fakes | `runs/kgbench/*/private/manifest.json` (8 failed); tests/kgbench/test_generate.py:145-159 | One real run past study; add a test with real stage functions on a recorded study | open |
| P1-1 | P1 | Gold not minimal: 2.6-2.9 propositions + 1.4-1.8 "essential" caveats per question; same caveat essential in 4 questions; penalises correct concise answers | A `private/gold.json` (Q19, Q22, Q10); B-Q04, B-Q22; `qualifications_incomplete` flag | Gold lists only what the question asks; caveats optional unless the question asks about limits; add `acceptable_alternatives` | open |
| P1-2 | P1 | Cross-paper dependence mostly fake: later papers restate earlier ones; 13 of 20 A questions single-paper; ~0 genuine two-paper outside citation fidelity | paper_c L23-33, paper_b L21-23 (A); `cross_paper.needed_to_answer` in A gold | Gate `single_paper_sufficient` / `synthesis_single_paper`; writer must not restate cited results in full | open |
| P1-3 = G14 | P1 | Question wording leaks the answer: 28% of A's propositions covered by closed-book Haiku; guessable flag needs 100%; 6 of 20 use a forbidden stand-in; 12 of 20 two-part | validation.py:379-381; A `public/questions.json` Q07, Q15, Q16, Q14 | Gate on closed-book coverage; reject questions stating the finding they ask for | open |
| P1-4 | P1 | Questions rest on claims that are unsupported/contradictory: `Result/established` on a design that cannot observe it (K26); contradicting gold items (A-Q08); B-Q03 "always" vs 94% | A `stages/study.json` K26; paper_c L105-106; B paper_b L58 | Study check: no `established` Result on a design lacking that observation; reject gold sets with contradictory items | open |
| P1-5 = G10 | P1 | Status inflation and citation drift reach gold; all attributions `accurate`, so citation fidelity has no negative class (A: 3 of 3 `supported`) | A study K16, K08, K19, K32; generate_knowledge.md:51 | Plan sets 0-2 unfaithful attributions; `validate_study` checks the count; check `fidelity` vs modal wording of source | open |
| P1-8 | P1 | Evidence sets incomplete (alternatives for 5 of 58 propositions) and passages are single sentences that do not entail their item | A gold Q10, Q15; E089, E001 | Add restatements as OR-alternatives by code; paragraph-level passages | open |
| P1-9 | P1 | Validation filters nothing (0 of 51 rejected); all flags diagnostic only | validation.py:366-384; A Q15 carries 3 flags and is released | Let named flags gate release or route to the review queue | open |

### P2

| id | sev | defect | evidence | minimal general fix | status |
|---|---|---|---|---|---|
| E10 | P2 | Evidence ids for repair-added passages depend on thread timing; replays miss the cache | validation.py:542-545; benchmark.py:741, 822-823 | Add new refs in question order after the pool, or id from (paper, passage) | in progress: integrity agent |
| X1 | P2 | run4 Q17/Q18 kept in the fixture but missing from `private/gold.json` (from task brief; not in the three audits) | A `private/gold.json` | Rebuild A and re-audit | in progress: integrity agent |
| E9 | P2 | Same bad reply twice gives identical prompt, so attempt 2 is a cache replay and can never succeed | llm.py:62-65, 270; `pilot_a_legal/private/calls_log.json` (`annotations.support.PaperC`) | Put attempt number in the repair text or skip cache for attempts > 0 | in progress: study agent |
| E15 | P2 | `validated.json` and `review_queue.json` cite evidence missing from pruned `ledger.json` (B: 8 of 29 gold, 3 of 4 queue items) | generate.py:151-156, 295-298 | Keep full ledger privately, or prune by "cited by any saved gold" | open |
| G7 | P2 | Four promise kinds = four archetypes, written in five places; no method/resource kind; "annotates" maps to `measured` | study.py:83-90, 530-552; add_promises.md:18 | Define once in Python and inject; add a "builds" kind | open |
| G8 | P2 | No cross-paper derived numbers (replication gap); Haiku-written numbers in statements bypass code; 120 prints as "120.000" | study.py:330-341; papers.py:185-191, 33-34 | Design can name a cited paper's reference measurement; derive in Python | open |
| G9 = P2-7 | P2 | Papers nearly free of numbers, sample sizes and references; approved papers have a taxonomy with no categories, empirical paper with no sample size | write_paper.md:20; papers.py:266-280; `pilot_b_taxonomy/private/stages/papers.json` | Knowledge step emits design facts (sizes, groups) as allowed numbers | open |
| G11 | P2 | Plan-prompt examples ("proposes the first taxonomy", two illustrations) reappear in both plans; other pilot B wording in repair/review prompts | plan_study.md:19, 41-42; repair_study.md:59, 61; review_study.md:31 | Replace with unrelated-field examples; add a replication/critique illustration | open |
| G12 | P2 | New citation check fails four-digit quantities as future years ("2030 documents"); never practice-run | papers.py:210-233 | Check only years printed next to a collection title | open |
| G13 | P2 | Whole corpus must fit in one prompt; `Paper[A-Z]` assumed; target is ~20 papers | benchmark.py:159, 459, 586, 572; validation.py:97 | Structural; retrieve per question, or accept a documented limit | open |
| G15 | P2 | Free-text role becomes a blocking "verdict" requirement; honest inconclusive paper blocks | study.py:560-571; pilot_a r3 `study_repair/v0.json` | Reviewer prompt: open/refuted outcomes deliver a "tests whether" role | open |
| E7 | P2 | Resumed study forgets resolved/known issues; files overwritten per invocation; cost split across invocations | study.py:831-838, 968-975; llm.py:247; generate.py:227-228 | Write under `private/invocations/<n>/`; load previous issue ledger | open |
| E8 | P2 | Resume point depends on `failed_stage == "study"` in the last manifest; accepted repairs lost silently | generate.py:90-97 | Decide from `best.json` (store plan key in it) | open |
| E11 | P2 | Stage cache key omits Python code and Python-filled prompt text; no `--no-reuse` | llm.py:346-352; papers.py:514-523; study.py:968-975 | Add code hash to `stage_key`; store producing prompt hash per artifact | open |
| E12 | P2 | `--fixture`, `--keep-candidates` untested; kept candidates leave no reuse trace | generate.py:255-259, 44, 257, 269 | Add tests; add `reused_explicitly` to `REUSE_EVENTS` | open |
| E13 | P2 | "Haiku only" is a substring check; nothing records which model answered | llm.py:131, 33, 77-78 | Exact id compare; store CLI per-model usage and fail on another model | open |
| E14 | P2 | Per-question cost wrong after batching; ~4,100 tokens/call CLI overhead unsplit; failed CLI attempts uncosted | validation.py:96, 160, 216; llm.py:422-432, 71-88 | Credit batches to all members; split overhead in totals | open |
| E16 | P2 | Question-first "code checks evidence against ledger" is circular; support is decided by Haiku only | benchmark.py:723-745, 261-262, 482-492 | State this in AGENTS.md and CONTRACT.md | open |
| E17 | P2 | Regression tests replay recordings in part; no unstable-reviewer case; no r4/r5 fixture; `make_ask` untested | test_study_repair_recorded.py:38-44; test_study_partial_repair.py:32-45 | Add r4 round-2 fixture (with G1a fix) | open |
| E18 | P2 | The prompt actually sent is not stored | llm.py:77, 247-249 | Store prompt or hash plus filled values per attempt | open |
| P2-1 | P2 | Defensible alternative answers scored as contradictions (A-Q15, B-Q12); no field for acceptable alternatives | A gold Q15 | Same field as P1-1 | open |
| P2-2 | P2 | Ambiguous questions pass the judge (A-Q06 kept with `qualifications_needed_kept: false`) | A gold Q06 | Gate on that flag (see P1-9) | open |
| P2-3 | P2 | Gold incomplete relative to corpus (A-Q07 practice evidence optional; B-Q22 word range) | A Q07; B Q22 | Cross-check gold against all passages that match the item | open |
| P2-4 | P2 | Rejections remove open synthesis questions (weak signal, small n) | `questions_practice_v3/private/candidates.json` | Re-measure on a larger run | open |
| P2-5 | P2 | One kind of uncertainty: every result hedged alike; verdicts never `contradicted`; hedge-everything system never wrong | A gold verdicts | Plan includes confident-yes and refuted outcomes | open |
| P2-6 | P2 | Repetitive question patterns (A strong, B mild) | A `public/questions.json` | Question prompt: vary form; practice run | open |
| P2-8 | P2 | Metadata contradicts own checks (`min_papers: 2` with `needed_to_answer: no`) | A gold Q16, Q22, Q15, Q19 | Derive `min_papers` from `cross_paper` by code | open |
| P2-9 | P2 | 20-question cap keeps flagged questions and drops clean ones | benchmark.py:389-411; B drops Q21, Q25, Q26 | `select` ranks by flags first | open |

### P3

| id | sev | defect | evidence | minimal general fix | status |
|---|---|---|---|---|---|
| B1 | P3 | Batching quality check: no harm found (small sample, not a defect) | reports/final/batching_quality_check.md | None; re-check on larger run | done |
| G16 | P3 | One link per paper pair; closed list of ten link kinds | study.py:236-237 | Allow multiple kinds per pair | open |
| G17 | P3 | Status requested for non-claims (Motivation, Assumption) | generate_knowledge.md:69 | Ask status only for claim types | open |
| G18 | P3 | Tests cover two shapes only; no replication, survey, confound | tests/kgbench/bench_fixtures.py | Add three fixtures (section 3, G6/G4) | open |
| G19 | P3 | Hand-set constants untested on a second idea (4-20 propositions, 1200 vs 1500 words, effort, plan dates 2027-2029) | study.py:97; papers.py:14, 196; write_paper.md:23 | Re-check after a third idea runs | open |
| G20 | P3 | "Words close to the statement" gives every paper the same texture | write_paper.md:18 | Writer prompt change | open |
| E20 | P3 | CONTRACT.md and README drift (3 step 5, 7 step 4, v1 path, CLI list, removed functions) | CONTRACT.md 0, 3, 7, 8; kgbench/README.md | Update docs (with G5) | open |
| E21 | P3 | Dead code (10 removals listed in engineering audit section 6) | engineering audit section 6 | Remove after commit (E4) and G5 | open |
| E22 | P3 | In-place writes; broken last JSONL line; no `result` key crash; no stop-reason read | generate.py:47-49; llm.py:56-58, 77, 383 | Write to temp then rename; tolerate bad last line | open |
| E23 | P3 | Unstable issue/claim identities; duplicate issue entries per round | annotations.py:264-266; study.py:131-143, 880-881 | Content-derived keys | open |
| E24 | P3 | Avoidable calls (whole-paper redo on one leaked id; near-duplicate compare calls) | papers.py; study.py `introduced()` | Patch only the offending paragraph; batch fresh issues per paper | open |
| E25 | P3 | Baseline abstract cut at 2,500 chars; audit labels baseline "automatic"; no study-id scan of papers | baseline.py:108; audit.py:57-58, 137-138 | Remove cut; read kind from manifest; add scan | open |
| P3-1 | P3 | Numerical-extraction bias small (A 1 of 20, B ~7 of 20) | A Q10; B Q19 | Monitor | open |
| P3-2 | P3 | Which table rows are "required" has no rule (B-Q02, B-Q05) | B gold | Rule: rows named in the question | open |
| P3-3 | P3 | v3 Q15 and Q22 share the same two propositions; clumsy rewrites | `questions_practice_v3` | Dedup by proposition set | open |
| P3-4 | P3 | Table header wording, 0.71 printed as 0.710, future publication years | A paper_b | Same as G8 `_fmt`, G19 dates | open |

## 2. Open P0/P1 fixes, grouped by file

Not listed here (owned by running agents; do not touch to avoid conflicts): G1a/E1/E2/E3/E9 in `study.py`
(`review_items`, `introduced`, `accept`, `finalize`, `_upsert`, `dependents`, `_remove`, `to_ttl`) and `llm.py` retry
text (study agent); E5/E10/X1 in `generate.py` `_write_outputs`, `audit.py`, `benchmark.py` evidence ids (integrity
agent); P1-6 in `baseline.py` and baseline prompts (baseline agent). Do the files below after those agents report.

| file | fixes | type |
|---|---|---|
| `study.py` (after study agent) | G4 (`check_plan`, `contract`: code); P1-4 (`validate_study`: no established Result on a design that cannot observe it); P1-5/G10 (attribution count by plan, check in `validate_study`); G1b (repair step shape) | code; G1b and P1-5 also need prompt edits |
| `prompts/repair_study.md`, `generate_knowledge.md`, `plan_study.md` | G1b (emit measurements per promise), P1-5 (plan sets unfaithful count), G11 examples | prompt: practice run first |
| `papers.py`, `study.py:95`, `benchmark.py:90-92`, `validation.py:480`, `generate.py:329` | G3 (non-word ids; `check_public` uses real ids) | code (deterministic); tests with "V1", "P300", "K40" |
| `generate.py`, `CONTRACT.md` | G5/E19 (question-first default, delete old branch, write 6b); E4 (code hash in manifest); E6 (end-to-end wiring test) | code + doc; the old-branch deletion also touches `benchmark.py`, `validation.py` (coordinate with integrity agent) |
| `benchmark.py` (`VAGUE_REFERENT`, `select`, gold shaping) | G6 regex; P1-1 gold cap and alternatives field; P1-8 alternatives by code; P1-3/P1-9 gates (with `validation.py:366-384`) | code |
| `prompts/questions_from_papers.md`, `gold_from_passages.md`, `write_paper.md` | G6 phrases, P1-1 caveat rule, P1-2 no full restatement, P1-3 no answer in the question | prompt: practice run before any test run |
| `prompts/_policy.md`, `classify_claims.md`, `write_paper.md` | G2 | no edit: run one ledger practice run first; edit only if it shows a defect |
| (no file) | P0-1: run one idea past study, then the third idea; no code | run |

## 3. Tuning-to-fixture risk (G6) and general alternatives

| fix | why it risks tuning | general alternative |
|---|---|---|
| G6 `VAGUE_REFERENT` list `reference|case|comparison|taxonomy` | Words come from `curate.py` nicknames of the one fixture | Delete the modifier list; keep determiner + head noun + verb, or leave "does the question name a document" to `question_review` (Haiku) with an unrelated-field example |
| G6 phrases in `questions_from_papers.md:37,47`, `gold_from_passages.md:35-36` ("the taxonomy paper", "typically") | Blacklist copied from 3 fixture candidates | Describe the fault in words ("a nickname for a source document"); examples from another field |
| P1-3 gate "closed-book coverage >= half" | 28% and 13% are two collections of one idea | Compute threshold per run (flag top quartile or above the run's median) and confirm on a second idea before gating |
| P1-1 cap "2 propositions + 1 caveat" | Counts come from A/B | Rule, not a count: required = propositions the question text asks for; caveats optional unless the question names limits |
| G4 "Method counts for conceptual" | Shaped by the taxonomy idea | Make witnesses per promise kind a table in Python and test on survey, replication, method fixtures (G18) |
| P1-5 plant "one overstated" | Earlier audit found "always one overstated"; it then became "always zero" | Plan chooses 0-2 per collection, validator checks the number, not a fixed one |
| G11 prompt examples | "taxonomy" examples echo pilot B | Illustrations from three unrelated fields; not from the dev ideas |

Rule for all of these: after the fix, run one practice run on a third idea (replication study is cheapest) before accepting.

## 4. Claims we may not make yet

- That the knowledge-guided generator produces collections for any idea. It has never finished one (G1, E6, P0-1).
- That curated-fixture results (A) describe automatic output. A is hand-curated; its papers were approved by hand.
- That knowledge-guided beats the baseline, or the reverse. Different idea, path and curation (P0-1).
- That there has been human review of the generator's output. All checks so far are deterministic code, Haiku, or Fable
  review agents; the one human approval is of the fixture papers.
- That gold is verified. Support for evidence is judged by Haiku (E16); some gold is non-minimal, leaky or rests on unsupported claims (P1-1, P1-3, P1-4).
- That citation fidelity is tested. No unfaithful attribution has ever been in a released set (P1-5).
- That cross-paper reasoning is tested. About 0-2 of 20 questions truly need two papers (P1-2).
- That released files pass the audit or are reproducible. Both finished runs fail `gold_sets` until re-exported; no code version is recorded (E4, E5).
- That every number in a paper is traceable. B's numbers are free-written (P1-6); A has 4 numbers in total.
- That cost figures are exact per question (E14), or that only Haiku served calls (E13).
- That the system generalises beyond the two dev ideas. Dead ends exist for survey-first, id-like terms, and conceptual-by-method (G3, G4); no third idea has run.
- The 7 changed prompts (`plan_study`, `generate_knowledge`, `write_paper`, `_policy`, `classify_claims`, `generate_questions`, `generate_gold`) have not been practice-run; no test run may use them yet (AGENTS.md).
