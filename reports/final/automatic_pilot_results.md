
## Pilot A (legal retrieval collection)

Idea (unchanged, `private/idea.json`): "Investigate why document-level dense retrieval struggles with localized relevance in legal documents." Options `{}`, 3 papers, `--question-first`, `--total-budget 4000000`. Haiku only.

**Reused.** `pilot_a_legal` (r1) and `pilot_a_legal_r2` hold byte-identical `plan/study/briefs/papers` stages, all generated automatically by older code (r1 later died in the ledger stage: `annotations.support.PaperC`, `check_support` returned the wrong item count). I copied r2's `idea.json` and `stages/` into `pilot_a_legal_r3/private/` and let `generate.py` do its documented reuse. The old plan had no promises; the plan was migrated (1 `add_promises` call). The old study (31 propositions, 3 designs, 0 measurements) was resumed and re-checked.

**Known failure confirmed.** The resumed study, checked by the current code, shows 10 open issues: `contract:PaperA.measured`, `PaperB.measured`, `PaperC.measured`, `PaperC.synthesis`, plus 6 `contribution_absent` (A.measured, B.measured, B.contribution, C.measured, C.synthesis, C.contribution). So the promised retrieval measurements really are missing, and the old study was never valid under the current contract.

| Attempt | Folder | Stage reached | Status |
|---|---|---|---|
| 1 | `runs/kgbench/pilot_a_legal_r3/` (log `pilot_a_legal_r3.log`) | study, repair round 1 | crashed, `KeyError: 'target'` |

No second attempt: no code file changed after the attempt (latest mtimes: study.py 17:52, validation.py 17:23, llm.py 16:22, generate.py 18:01, all before the 18:09 start), so the same crash would recur.

**Issues per repair round.** Round 0 (resumed study): 10 discovered, 0 introduced. Round 1: the repair ops were never applied; the crash happened before any assessment. Repair rounds 2 and 3 not reached.

**Root cause.** The `repair_study` reply upserted K32 with relations written as `{"kind": "derivesFrom", "to": "K31"}`; the contract shape is `{"rel", "target"}`. `study.try_ops` -> `dependents` (study.py:618, `{r["target"] for r in p["relations"]}`) dereferences the key directly. `apply_ops` (study.py:643-666) only validates the op envelope, not the item shape, and `try_ops` runs `dependents` on the new study before `validate_study` can report the malformed relation. Only `ValueError` is handled by the caller (study.py:892), so a `KeyError` escapes and kills the whole study stage and the run. Contributing factor: the relation shape appears nowhere in `prompts/repair_study.md` (the only example item has `"relations": []`; the prompt lists relation names but not the object keys), so Haiku guessed. Both parts are general, not topic specific.

**Proposed smallest general fixes (Pilot B agent's area: study repair).**
1. In `study.try_ops` (study.py:~951) wrap `apply_ops` + `dependents` + `assess` so `KeyError/TypeError/AttributeError` from a malformed item become a rejected round with feedback "your last ops were rejected: <why>", like `ValueError` (or have `apply_ops` check `relations` items have string `rel` and `target`, and raise ValueError). A malformed LLM item must fail the item, not the stage (CONTRACT section 10).
2. Add one example item with a non-empty `"relations": [{"rel": "supports", "target": "K02"}]` to `prompts/repair_study.md` (a prompt change needs a practice run first).
3. Use `r.get("target")` in `dependents` (study.py:618, and 700, 755, 1088) as a defence.

**Not reached:** papers, integrity (ledger), question-first questions, gold, validation. Papers produced: 0 new (3 old papers exist in the stage cache, but they were written from the study without measurements and were not re-checked). Questions kept / rejected / review queue: not applicable. No example questions.

**Calls and new tokens (attempt 1, total 3 calls, 38,917 in + 7,492 out = 46,409 new tokens, about 0.011 USD):** plan 1 call (5,622 in / 612 out), study 2 calls (33,295 in / 6,880 out; the review calls of the resumed study and the first repair call), all other stages 0. Budget 4M: 1.2% used.

Preserved folders: `pilot_a_legal/`, `pilot_a_legal_r2/`, `pilot_a_legal_r3/` (manifest, `private/study_repair/{v0,best,ops_1,issues,minor}.json`, `calls_log.json`).

## Pilot B (taxonomy collection): FAILED at the study stage, three resumed attempts (r3, r4, r5)

Status: no papers, integrity check, questions, gold or validation were reached, so there are no kept/rejected/review-queue numbers and no example questions. Nothing here is a result about question quality.

Reused: the plan, briefs and papers stages of `pilot_b_taxonomy_r2` (automatic, Haiku-written), and its study as resume point (r3: `study_repair/best.json`; r4: r3's best; r5: r4's latest accepted version v3). Settings: `--question-first --questions 20 --candidates 20 --total-budget 4000000`. Run folders: `runs/kgbench/pilot_b_taxonomy_r3`, `_r4`, `_r5` (r2 untouched). Measured new tokens (in+out): r3 238,499 (12 calls), r4 175,670 (9), r5 198,122 (9); total 612,291 of the 4M budget.

Code added first: per-operation study repair (`study.reduce_ops`, used in `_Build.run`), question-first wiring for full runs (`generate.py`: `--question-first`, shared `_question_first`), `best.json` = latest accepted version. Regression tests use the saved r2/r3 artifacts.

What happened, per attempt (issues.json and v*.json in each `study_repair/`):
- r3: round 1 ops fixed the 5 starting issues but were rejected (new `wrong_relation:K27,K38`); the reduced ops (K38 reverted) were also rejected (`wrong_relation:K40,K41`). Round 2 accepted; round 3 rejected because PaperC.conceptual/.contribution came back (the ops touched only K15 and K35). 
- r4 (resumed): v0 reports 1 blocking issue; after round 1 two PaperA issues; after round 2 seven PaperB/PaperC `contribution_absent`; round 3 leaves 3 (PaperC). Fails: 3 blocking after 3 rounds, not removable.
- r5 (resumed from r4 v3): 2 starting issues, 7 after round 1, 6 after round 3. Fails the same way.

Root cause: see the final report of the Pilot B agent (scoped review shows a paper's requirements but only a few of its items).

## 9 Dec 2026: study-review scope fix, relation/optional-key guards, aborted pilots

Code (services/paper-factory/src/paperfactory/kgbench/study.py): review_items shows every item of a paper whose
requirements are under review (read-only context); upserts fill omitted optional keys (about, design, attributes_to,
fidelity, relations, baseline, context) from the replaced item, else empty; finalize fills them too; relation targets
must be strings; round 0 review is guarded and raises StageError. Tests: 277 passed; ruff clean.

Pilot runs: by the coordinator's change of plan (study stage to be simplified), Task C was cancelled.
Pilot B r6 (resumed from r5 best.json, --question-first, --total-budget 2000000) had started and was stopped by
the coordinator's instruction; partial dir kept: runs/kgbench/pilot_b_taxonomy_r6. Stages reached: study repair
only (no papers, ledger, questions). With the scope fix the repair versions were v0 blockers
[PaperB.measured, wrong_relation K08,K26] -> v1 [status_unsupported K15,X2; attribution K16,K36; PaperC.qualitative]
-> v2 [status_unsupported K15,X2] -> v3 [] (all accepted). Kept/released questions: none. Token/cost numbers were
not recorded (the run wrote no manifest before it was stopped; 8 attempts logged). Pilot A r4 was not run.
Audit was not run (no complete run).
