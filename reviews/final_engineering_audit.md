# Final engineering audit: kgbench generator

Date: 2026-12-09. Reviewer: independent, read-only. No model calls were made.

Scope: `services/paper-factory/src/paperfactory/kgbench/` (code, prompts, `CONTRACT.md`), tests in
`src/paperfactory/tests/kgbench/`, runs under `runs/kgbench/`, `reports/final/cost_analysis.md` and
`leakage_audit.md`.

What I ran (all read-only):
- `uv run pytest src/paperfactory/tests/kgbench -q` → 258 passed.
- `python -m paperfactory.kgbench.audit` on `curated_fixture_b/run4` and `baseline_practice_001` (no `--json/--md`).
- Three small in-memory scripts (scratchpad, nothing written to the repo): rebuilt what the reviewer was shown
  in each Pilot B round with `study.review_items`; recomputed the ledger pruning from the saved `validated` stage;
  fed `validate_study` items with an omitted null field.

Paths below are relative to `services/paper-factory/src/paperfactory/kgbench/` unless they start with `runs/`,
`reports/` or `tests/`. Line numbers are those of the files on disk at audit time (study.py mtime 18:13,
generate.py 18:24, benchmark.py 18:31).

## 1. Short verdict

- The question, gold and validation half works on hand-curated papers and on the simple baseline.
- The automatic half (idea → study → papers) has never finished a run. The claimed root cause is real and I could
  reproduce it from the saved artifacts. It is not the only cause.
- The two runs that did finish have private files on disk that fail the project's own release audit. The code
  fix exists; the files were not rebuilt.
- Nothing in `kgbench/` is committed to git, and no manifest records a code version.

Counts: **P0 1, P1 5, P2 13, P3 6** (25 findings). Safe-removal list: 10 entries (section 6).

Severity used here: P0 = the system cannot do its main job. P1 = wrong or unusable output, or a crash that is
likely. P2 = wrong numbers, lost state, weak guarantees. P3 = cleanup and small risks.

## 2. Known context: checked, not trusted

| Claim | Verdict | Evidence |
|---|---|---|
| Pilot B fails at study in r3–r5 | True | `runs/kgbench/pilot_b_taxonomy_r{3,4,5}.log` end in `StageError: study: N blocking issues remain after 3 rounds` (N = 2, 3, 6) |
| Root cause = scoped re-review (`study.py` ~763–781) | True, and worse than described (E1). Not the only cause (E2) | section 3, E1 and E2 |
| Per-op repair (`reduce_ops`) was added | True (`study.py:715-750`, used at `936-950`). Real runs: tried once, failed once | `runs/kgbench/pilot_b_taxonomy_r3/private/study_repair/ops_1.json` (`partial.accepted: false`); no other `ops_*.json` has a `partial` key |
| Pilot A `KeyError` fix landed | Partly. The `relations` shape is fixed. The same crash class is still open (E3). Pilot A was not rerun | `study.py:679-683`, `930-933`; `tests/kgbench/test_study_partial_repair.py:117-139`; only `runs/kgbench/pilot_a_legal_r3.log` exists (KeyError) |
| Ledger pruning bug in `generate.py` fixed | True in code (`generate.py:151-156`). The saved runs still hold the broken ledgers (E5) | audit run today: `gold_sets` FAIL on run4 and on `baseline_practice_001` |
| Validation batching halved calls | True for run4: 52 calls, 454,360 new input tokens (`runs/kgbench/curated_fixture_b/run4/private/manifest.json`). I did not recount run3's 107 | `reports/final/cost_analysis.md` table 1 |

## 3. Findings

Each finding says what breaks and who feels it, then the evidence, then the smallest fix.

### P0

**E1. A partial re-review reports "contribution missing" for papers it was barely shown. These false reports
become blockers. No automatic run can pass the study stage.** (Fix known, not applied by user decision.)

- What happens: after a repair, the reviewer sees only the touched items and their direct neighbours
  (`study.py:759`, `props`), but is told to judge **every** requirement of every paper that owns one of those
  items (`study.py:763`, `779-780`). The prompt says "`requirements_under_review` are the ones to judge now"
  (`prompts/review_study.md`, Inputs).
- Rebuilt views (my script, `review_items` on the saved versions):
  - r4 round 2: PaperB 1 of 13 propositions shown, PaperC 2 of 16. All 7 PaperB and PaperC requirements were
    under review. The reviewer returned 7 `contribution_absent` issues.
  - r4 round 1: PaperA 2 of 12 shown → 2 `contribution_absent` for PaperA.
  - r5 rounds 1 and 2: PaperB 1 of 15, PaperC 2 of 17 → the same 7 issues again.
- Proof that they are false: `runs/kgbench/pilot_b_taxonomy_r4/private/study_repair/v2.json`, issue
  `contribution_absent:PaperB.measured`, says "The knowledge has no such results, no measurements". The same
  file's study has design X2 of PaperB with 4 measurements and Results K14, K17, K33. The next full review
  (r5 `v0.json`) no longer reports the three PaperC issues that r4 ended on.
- Second half of the bug, not in the known context: the false reports are never blamed on the repair.
  `introduced()` returns "pre-existing" whenever the ops did not touch the issue's targets or that paper's items
  (`study.py:990-992`). So they are logged as `discovered`, the repair is accepted, and the false issues stay
  open and blocking. `issues.json` of r4: 9 of 10 keys entered as `discovered`; the run ended on 3 of them.
- `reduce_ops` cannot help: there is nothing to revert, because the repair was accepted.
- A test pins the faulty behaviour: `tests/kgbench/test_study_repair_recorded.py:79-84` asserts that a scope of
  one proposition (`K27`) puts all of PaperC's requirements under review.
- Smallest fix: when a paper's requirement is under review, show all of that paper's propositions, designs and
  measurements; or put a requirement under review only when the scope holds the whole paper. Change the test at
  line 84 with it. This is a view change, not a prompt change, but run a practice run first anyway.

### P1

**E2. The reviewer is not a steady judge. Fixing E1 alone is not shown to make the loop finish.**

- Same study, new full review, different blockers. r3's `best.json` (v2) and r4's `v0.json` hold identical
  entities, designs, propositions and measurements (checked). r3 ended with
  `[contribution_absent:PaperB.measured, status_unsupported:K15,X2]`. r4's full review of the same content
  found only `[plan_conflict:K02,PaperA]`. r4's v3 and r5's `v0.json` are also identical (checked); r5's full
  review found two issues, neither among r4's three open ones. The `review_study` prompt file is the same in all four
  manifests (r2–r5: hash `4bc7b0a395`). Python code changed between the runs (traceback line numbers differ),
  so text that Python fills into the prompt may have changed; the prompts sent are not stored (E18).
- "Resolved" means "not reported again by this one call" (`study.py:1003-1004`). `PaperB.measured` was
  `resolved` in r4 round 3 and is open again in r5 round 0.
- Deleting an item was accepted as fixing a missing requirement: r5 `ops_3.json` is one `remove K45`, and
  `issues.json` marks `contribution_absent:PaperC.qualitative` as `resolved, accepted` in round 3. The repair
  prompt (rule 2) and `fallback()` (`study.py:1032`) both forbid this; `accept()` has no such guard.
- Who feels it: every automatic run. Three rounds per invocation are spent chasing a moving target.
- Fix direction: review requirement issues with full paper context only; refuse "resolved" for a requirement
  issue when the ops only remove items; before more pilots, measure reviewer agreement on one fixed study
  (same input, several calls) so the stop rule can be set from data.

**E3. An item that leaves out a null field passes the Python checks and then crashes the stage.** This is the
Pilot A `KeyError` class; only the `relations` case was fixed.

- Repro (in memory, no model): delete `about` or `design` from one proposition of the test fixture
  `study3()`. `validate_study` returns no issue. `review_items` and `dependents` raise `KeyError('about')` /
  `KeyError('design')`; `to_ttl` raises for `fidelity` and `attributes_to` too. A measurement without `context`
  gives `KeyError('context')`.
- Where: `validate_study` uses `.get` (`study.py:449-490`); `dependents` (`618-640`), `review_items`
  (`759-766`), `_remove` (`699`), `to_ttl` (`1094-1108`) index directly.
- Round 0 is not guarded: `self.assess(cur, stage="study.review.0")` at `study.py:907` is outside the
  `try` at `928-933`. A freshly generated study with one omitted key kills the run with a raw `KeyError`.
- A missing `fidelity` or `attributes_to` survives the whole pipeline and crashes `to_ttl` in `_write_outputs`
  (`generate.py:289`), after every stage has been paid for; the bad study is cached, so each rerun crashes again.
- Fix: in `finalize` and `_upsert`, fill missing optional keys with `None`/`[]` (or make `validate_study` report
  a `schema` issue for a missing key). Add the three cases above as tests.

**E4. No code version exists for any run.**

- `git status` in `services/paper-factory`: `?? src/paperfactory/kgbench/`, `?? src/paperfactory/tests/kgbench/`.
  In the parent repo `reports/` and `reviews/` are untracked and `runs/` is ignored.
- Manifests record prompt hashes and settings (`generate.py:60-69`) but no code hash.
- The code moved while runs were made: the same `fallback` raise is at `study.py:1018` in the r3 log, `1021`
  in r4, `1033` in r5. `generate.py` (18:24) and `benchmark.py` (18:31) are newer than the last finished run
  (`baseline_practice_001`, 18:22).
- Who feels it: anyone who must reproduce a number or explain why r3 and r4 differ.
- Fix: commit `kgbench/` and its tests now; write the git commit (or a hash of `kgbench/*.py`) into the manifest.

**E5. The only two finished run families have private files that fail the release audit, and the pipeline
reported them as `ok`.**

- Audit today: `curated_fixture_b/run4` and `baseline_practice_001` both FAIL `gold_sets` ("unknown evidence
  ref"). `public_clean`, `ledger_spans`, `synthetic_labels`, `release_rules` pass.
- Size of the gap (recomputed from `private/stages/validated.json` with the current code):
  baseline ledger on disk 70 evidence records, needed 107; run4 on disk 86, needed 122. With the current
  pruning both pass.
- The files predate the fix: baseline `ledger.json` 18:22:21, `generate.py` 18:24:03.
  `reports/final/baseline_comparison.md` (18:23) was written from those files; it quotes evidence "from the
  ledger" (line 46).
- Root weakness: `_write_outputs` runs only `check_public` (`generate.py:285`). The audit is a separate command,
  so a manifest can say `status: "ok"` while gold points at evidence that is not in the ledger.
- Fix: rerun both from cache (0 new calls expected) and call `audit.audit()` at the end of `_write_outputs`;
  a failed audit should set a non-`ok` status.

**E6. The automatic path has never run end to end, and its wiring is tested only with fakes.**

- All 8 automatic manifests are `failed` (stage `study` or `ledger`). Only `baseline_practice_001` and the
  curated fixture runs reach questions (`runs/kgbench/*/private/manifest.json`).
- The full-run question-first branch (`generate.py:199-203`: integrity ledger, then questions from the repaired
  papers) is covered by one test where every stage function is replaced
  (`tests/kgbench/test_generate.py:145-159`).
- Who feels it: the first run that gets past the study stage will be the first real test of papers → integrity
  repair → question-first hand-over with current code.

### P2

**E7. A resumed study run forgets what the earlier run learned.**
- `_Build` starts empty: `resolved`, `known`, `ledger` (`study.py:831-838`). On resume only the study content
  is loaded (`968-975`). So the "do not bring back a resolved issue" guard (`1004`) does not span invocations,
  and `repair_rounds` restarts at 3 each time (r2→r5 used 12+ rounds on one study).
- Files are overwritten in place: `study_repair/v0..vN.json`, `ops_N.json`, `issues.json`; `attempts/` numbering
  restarts at `0001` (`llm.py:247`); `calls_log.json` and `manifest.json` hold only the last invocation
  (`generate.py:227-228`, `302-303`). History survived only because folders were copied by hand
  (`pilot_b_taxonomy_r2_run1_failed`, `curated_fixture_b/run3/private/attempt1_budget_stop/`).
- Fix: write each invocation under `private/invocations/<n>/` and load the previous issue ledger on resume.

**E8. The resume point depends on one field of the last manifest.**
`_best_working_study` uses `best.json` only if `manifest.failed_stage == "study"` (`generate.py:90-97`). If the
next invocation fails earlier (for example the CLI is down during `plan`), the run after that ignores `best.json`
and resumes from the older `stages/study.json`, and `save()` then overwrites `best.json`. Accepted repairs are
lost without a message. Fix: decide from `best.json` itself (store the plan key in it).

**E9. A retry that gets the same bad reply twice is replayed from the cache and can never succeed.**
The repair prompt is `base + fails + previous reply` (`llm.py:270`); the reply cache is keyed by the prompt
(`llm.py:62-65`). Same reply and same failures → same prompt → cache hit. Seen in
`runs/kgbench/pilot_a_legal/private/calls_log.json`, `annotations.support.PaperC`: attempt 1 and attempt 2 both
`prompt_chars 22297`, attempt 2 `cached: true`, same failure. That run then failed with
"check_support failed after 3 tries" (its manifest), so one of the three tries was never a real try. Fix: add the
attempt number to the repair text, or skip the cache for attempts > 0.

**E10. Evidence ids depend on thread timing.**
Gold repairs run in a thread pool (`validation.py:542-545`) and each adds evidence with the next free number
(`benchmark.py:741`, `822-823`). So `E###` for repair-added passages can differ between two replays of the
same cache; later judge prompts contain those ids and miss the cache (3 paid calls in a replay, noted in
`reports/final/cost_analysis.md`, Notes). Fix: collect new refs per question and add them in question order
after the pool ends, or derive the id from (paper, passage).

**E11. A changed prompt always changes the reply-cache key, but three other layers can serve old work.**
- Reply cache: correct. Key = model + effort + full prompt text (`llm.py:61-62`).
- Stage cache: key = the stage's prompt hashes, policy, ontology, model, inputs (`llm.py:346-352`). It does not
  include the Python code, nor the text Python writes into prompts (`KINDS`, `PROMISES` in `study.py:50-90`,
  `_INSTRUCTION` in `papers.py:92-98`, `REPAIR` in `llm.py:216-222`). After a Python-only fix, a stage is
  reused unless someone deletes `private/stages/<name>.json`.
- Reuse layer: an old paper is reused when its brief is unchanged, whatever `write_paper.md` now says
  (`papers.py:514-523`); an old study is resumed whatever `generate_knowledge.md` now says
  (`study.py:968-975`). There is no `--no-reuse` flag.
- The manifest lists the prompt hashes at write time (`generate.py:61`), not the ones that produced each
  artifact.
- Fix: add a code hash to `stage_key`; store the producing prompt hash with each reused artifact.

**E12. `--fixture` and `--keep-candidates` have no tests, and kept candidates leave no trace.**
- No test calls `generate_downstream` or uses `keep_candidates` (grep over `tests/kgbench/`).
- `--keep-candidates` takes whatever `qf_candidates` stage file is in the folder, whatever its key, and does not
  re-check it (`generate.py:255-259`); `llm.previous` says the taker must check (`llm.py:355-357`).
- The event is `reused_explicitly`, which is not in `REUSE_EVENTS` (`generate.py:44`). run4's manifest `reuse`
  lists only `qf_gold`; nothing says the 22 questions were not generated in that run.
- The event text hard-codes "the fixture's 22 questions" (`generate.py:257`).
- Production is not weakened: the flag is ignored with `--idea`, and fixture runs are marked
  `curated_fixture: true` (`generate.py:269`). The fixture path skips study review and the integrity stage by
  design (`generate.py:232-236`).

**E13. "Haiku only" is a name check on the request, not a record of what answered.**
- `Config` accepts any id that contains "haiku" (`llm.py:131`). Checked: `claude-3-haiku-20240307` and
  `not-haiku-qwen2.5` are accepted. `KGBENCH_MODEL` overrides the default (`llm.py:33`). Project rule:
  `claude-haiku-5-5` only.
- The cache stores the requested model and the usage block (`llm.py:77-78`), not the CLI's per-model usage, so
  no file proves which model served a call. The usage block carries a `fallback_credit` field (null in the
  sampled record).
- No fallback exists in the code: every call goes through `claude -p --model <id>` (`llm.py:66-69`); all 1,400
  records in every `calls.jsonl` under `runs/kgbench/` name `claude-haiku-5-5` as the requested model.
- Fix: compare with the exact id; store the CLI's model-usage block and fail if it names another model.

**E14. Cost numbers are right in total per invocation, wrong or blind in four places.**
- Replays are kept apart from new calls and are not charged (`llm.py:399-407`); thinking tokens are a part of
  output tokens and are reported as such. run3's replay shows 111 calls, 0 new, cost 0. This part is correct.
- Per-question usage is wrong since batching: a batch stage is named after its first question
  (`validation.py:96`, `160`, `216`) and `usage_by_question` credits that question (`llm.py:422-432`). run4's
  manifest has entries for 14 of 22 questions; Q01, Q06, Q11, Q16, Q21 carry the batches.
- About 4,100 input tokens per call are the CLI's own overhead (fit of `in` against `prompt_chars`: 4,185 in
  run4, 4,032 in the baseline; a 1,587-character prompt cost 4,377 input tokens). That is 48% of run4's and 45%
  of the baseline's "new input". The report mentions the overhead once but the totals are not split.
- Almost all input is billed as a 1-hour cache write and never read back (run4: 420,508 written, 33,748 read).
  Worth checking whether the CLI can turn prompt caching off for these one-shot calls.
- CLI attempts that time out or return `is_error` are retried up to 4 times (`llm.py:71-88`) and never appear
  in the log or the cost.
- Cost of a collection built over several invocations must be added by hand (E7).

**E15. Private review files point at evidence that the shipped ledger no longer holds.**
`ledger.json` is pruned to the released questions (`generate.py:151-156`), but `validated.json` and
`review_queue.json` keep gold for all questions (`generate.py:295-298`). Baseline, even with correct pruning:
8 of 29 gold entries and 3 of the 4 review-queue items cite evidence ids that are not in `ledger.json`. A human
reviewer of the queue cannot look the passages up there. Fix: keep the full ledger privately, or prune by
"cited by any saved gold".

**E16. In question-first mode, "code checks every evidence reference against the ledger" is circular.**
The ledger is built from the gold's own passage choices (`benchmark.py:723-745`), and `gold_problems` then
treats every ledger id as verified and in the pool (`benchmark.py:261-262`). What code really checks: the
passage id exists (`_ref_sets_problems`, `benchmark.py:482-492`), spans and hashes match, and citation-fidelity
paths use both papers. Whether a passage supports a statement is decided only by Haiku (`judge_gold`). Say so
in `AGENTS.md` and `CONTRACT.md`.

**E17. The regression tests replay recordings only in part, and none covers the failure that blocks the system.**
- "Recorded" review replies are edited before use (`with_req`, `tests/kgbench/test_study_repair_recorded.py:38-44`,
  adds the requirement id the recording predates).
- The per-op tests replace the reviewer by a deterministic function of the study
  (`tests/kgbench/test_study_partial_repair.py:32-45`). A reviewer that changes its mind (E2) is never simulated.
- No fixture from r4 or r5; one test asserts the E1 behaviour.
- `make_ask` (CLI call, cache, retries) has no test. End-to-end tests replace the stage functions.
- Fix: add the r4 round-2 case as a fixture (study v1 + ops_2 + the saved review reply) and assert that no
  requirement of an unseen paper is judged.

**E18. The prompt that was sent is not stored anywhere.**
`calls.jsonl` holds key, model, effort, reply, usage (`llm.py:77`); `attempts/*.json` hold stage, fails, reply
(`llm.py:247-249`). To see what the reviewer saw in r4 I had to rebuild it from code, which is only valid if
the code has not changed (E4). Fix: store the prompt (or prompt hash plus the filled values) with each attempt.

**E19. Without `--question-first` the CLI runs the old ledger-based question path.**
`question_first` defaults to `False` (`generate.py:160`, `317-318`). That branch (`generate.py:204-218`) has
never finished a real run, and since the integrity stage now judges only required occurrences
(`annotations.py:415`) it would build questions from a much smaller pool. All recent runs passed the flag by
hand. Fix: make question-first the default, then remove the old branch (section 6, item 10).

### P3

**E20. Contract and README drift.** `CONTRACT.md` §3 step 5 still says "fewer new blocking issues than
resolved" (code: none introduced, discovered ones ignored, per-op retry); §7 step 4 still describes
`blind_answer_retry` and rejection on blind disagreement (code: diagnostic plus one gold repair,
`validation.py:306-313`); "CONTRACT 6b" is cited in `generate.py:233` and `benchmark.py:417` but the file has
no 6b; §0 says old prompts live in `prompts/v1/` (there are v1–v9); the CLI list in §8 lacks
`--question-first`, `--fixture`, `--keep-candidates`, budgets. `kgbench/README.md` names functions that no
longer exist (`repair_paper`, `find_unplanned`) and omits baseline, audit and question-first.

**E21. Dead code.** See section 6.

**E22. Fragile file handling and call wrapper.** Stage files, manifests and `best.json` are written in place
(`generate.py:47-49`, `llm.py:383`); a kill mid-write leaves broken JSON that stops the next run. One broken
last line in `calls.jsonl` makes `make_ask` raise at start (`llm.py:56-58`). `out["result"]` raises an uncaught
`KeyError` if the CLI's JSON has no `result` (`llm.py:77`). One hung call can take 4 × 900 s. The CLI's stop
reason is not read, so a reply cut by an output limit is seen only as bad JSON and retried with a longer prompt.

**E23. Some identities are not stable.** Claim keys in paper repair are a running counter
(`annotations.py:264-266`); a claim found again in a rewritten paragraph gets a new key and counts as a new
problem unless the `previous` list catches it. `align` gives a new issue the key of the first known issue of
the same kind that shares one target (`study.py:131-143`), and `known` also holds issues of rejected candidates
(`study.py:880-881`). `issues.json` gets two entries per round on the per-op path (r3:
`contribution_absent:PaperA.conceptual` has `(1, resolved, false)` twice).

**E24. Avoidable calls.** One leaked id makes the writer redo the whole paper (round 1 of Pilot B: all three
papers failed attempt 0 on "internal ids printed", about 27k output tokens). `introduced()` makes one review
call per fresh issue; r4 round 1 made two near-identical `study.compare.1` calls for two requirements of the
same paper. `compare_coverage` often fails its first try on `verdict_agreement` when the answer has no verdict
(all 3 failed attempts in run4 and the baseline).

**E25. Small items.** Baseline cuts the cited abstract at 2,500 characters (`baseline.py:108`), against the
"nothing is cut" rule. `audit._kind` decides "curated" from a path substring and labels the baseline run
"automatic" (`audit.py:57-58`); a manifest status other than `ok` is only a note (`audit.py:137-138`). The audit
does not scan papers for the study's real ids, and the baseline's paper check has no id check
(`baseline.py:111-133`); today's public files are clean (0 hits for `Paper[A-C]` in both finished runs).
`retries_by_stage` cannot be set from the CLI. `fill` leaves an unknown `{{placeholder}}` in the prompt without
an error (`llm.py:195-203`); all current prompts match their call sites (checked).

## 4. Are the original failure mechanisms resolved?

| Mechanism | Status | Evidence |
|---|---|---|
| Truncation (repair prompt cut the previous reply) | Resolved | `llm.py:216-222`, `270`; `tests/kgbench/test_failed_pilot.py:36-58` uses the real 21,937-character reply. Residual: output-limit cuts are not detected (E22); baseline abstract cut (E25) |
| Full regeneration of the study on repair | Resolved for the study | ops only: `study.py:643-666`; untouched items stay equal (`tests/kgbench/test_failed_pilot.py:114`). Residual: any check failure in a paper or a JSON reply redoes the whole reply (E24) |
| All-or-nothing repair acceptance | Partly | `reduce_ops` reverts the blamed ops once. Unit test passes on the recorded r2 case with a deterministic reviewer. Real runs: 1 attempt, 0 accepted (r3 `ops_1.json`). It cannot help with E1, where the repair is accepted and the false issue stays |
| Scoped-review false positives | Not resolved | E1, reproduced from r4 and r5 artifacts |

## 5. Topic checklist

| Topic | Result |
|---|---|
| Repair acceptance | E1, E2 |
| Stable issue identities | Requirement keys are stable (`study.py:117-118`). Others: E23 |
| State preservation, resume | E7, E8 |
| Caching and invalidation | Reply cache correct; stage and reuse layers: E11; thread-order ids: E10 |
| Failure boundaries | Good in validation: a bad item fails alone (`validation.py:52-63`, `388-398`; seen in run4 `compare.closed:Q20`). Bad in study: E3. Infra errors stop the stage; the reply cache makes the rerun cheap |
| Structured outputs | Hand-written shape checks; first JSON object in the reply (`llm.py:206-213`). Adequate; E3 is the gap |
| Passage offsets, document hashes | Correct on both finished runs (`ledger_spans` PASS today) |
| Public / private separation | `public_clean` PASS today; public questions hold only id and text. Gaps: E25 |
| Model enforcement | E13 |
| Cost accounting | E14 |
| Duplicate calls | No duplicate cache keys in any `calls.jsonl` checked (r5, run3, run4, baseline). Wasted or near-duplicate calls: E9, E24 |
| Retry limits | Bounded everywhere: 4 CLI tries × (retries + 1) attempts; 3 study rounds; 2 paper rounds. Not bounded across invocations (E7). No default token budget (`llm.py:122`) |
| Reproducibility | Only through the reply cache; weakened by E4, E10, E18 |
| Tests: recorded vs mocked | E17 |
| Test-only bypasses | E12. None reachable from `--idea` |

## 6. Dead code and safe removals

Safe now (no production caller; run the tests after):
1. `validation.blind_answer_retry` (`validation.py:115-119`; its docstring says unused).
2. `prompts/blind_answer_retry.md` (only used by item 1; still hashed into every manifest).
3. `validation.AGREEMENT` (`validation.py:21`), never read.
4. `study.REQ_KINDS` (`study.py:784`), never read.
5. `papers._to_template` (`papers.py:453-457`), never called.
6. `study.issue_key` (`study.py:146-147`); one assertion in `tests/kgbench/test_study.py:225` goes with it.
7. `validation.duplicates` (`validation.py:278-281`); production uses `jaccard` inline (`validation.py:573`). Two test lines go with it.

Safe after the first git commit (they are the only record of old prompt text today; 48 of 49 prompt hashes in
the saved manifests resolve to a file there):
8. `prompts/v1/` … `prompts/v9/` (48 files, never loaded: `llm.py:183-192`; 6 are byte-identical copies).
9. `ontology/v1/ontology.ttl` (never loaded: `llm.py:32`).

Safe after question-first becomes the default (E19), with test changes:
10. The old ledger-to-question path: `benchmark.py` `question_problems`, `occurrences_for_prompt`,
    `generate_questions`, `question_pool`, `fixed_verdict`, `verified_evidence`, `_check_gold`, `_finish`,
    `_gold_input`, `_gold_batch`, `generate_gold` (lines 52-57, 112-202, 309-383); prompts
    `generate_questions.md`, `generate_gold.md`; `generate.py:204-218` and the `candidates`, `gold`, `select`
    entries of `STAGE_PROMPTS`; the non-question-first branches in `benchmark.gold_problems` (`263-264`,
    `302-305`) and `validation._validate_one` (`362-365`). Tests to move first: `test_benchmark.py`
    (question and gold tests), `test_policy_regressions.py` (`test_m_*`), ledger-mode cases in
    `test_validation.py`. Keep `annotations.py`: it is the integrity stage.

Do not remove: anything under `runs/kgbench/` (it is the evidence), `tests/kgbench/fixtures/`.

## 7. Suggested order of work

1. Commit `kgbench/` and tests; add a code hash to manifests (E4).
2. Fix E3 (missing keys) with three tests. Small and independent.
3. Decide on E1; if fixed, add the r4 round-2 fixture test and change the test at
   `test_study_repair_recorded.py:84`.
4. Rebuild run4 and the baseline from cache and make the audit part of the run's success (E5).
5. Measure reviewer agreement on one fixed study before the next pilot (E2).
