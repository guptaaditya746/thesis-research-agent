# Study generation failure audit: `failed_pilot_001`

Read-only audit, 9 Dec 2026. No model calls were made. Evidence comes from replaying the 13 cached Haiku replies
through the current code with a mocked `cfg.ask`.

Scope: `services/paper-factory/src/paperfactory/kgbench/` (`study.py`, `llm.py`, `prompts/plan_study.md`,
`prompts/generate_knowledge.md`, `prompts/review_study.md`, `ontology/ontology.ttl`, `CONTRACT.md`) and
`runs/kgbench/failed_pilot_001/`.

Labels used below: **confirmed** = measured on the stored replies; **judgement** = my reading of a reviewer issue
(one auditor, not re-checked by a second reader); **hypothesis** = plausible, not testable without a new run.

---

## 1. Executive summary

- **The repair loop never repaired the study. It rebuilt more than half of it blind, six times.**
  `llm.py:95` cuts the previous answer to 12,000 characters. The answers were 21,040 to 23,336 characters. Each
  repair prompt showed propositions K01 to K15/K16 and **zero result rows**. Everything after that (the rest of
  PaperB, all of PaperC, all results) was regenerated from the plan. Confirmed: across the 5 repairs, 1 of 102
  hidden propositions came back unchanged; in the visible part 56 of 76 did.
- **The reviewer does not hold still.** On text that had not changed since an earlier review, it raised a new
  issue in 4 of 5 re-reviews (6 issues in total). So even a perfect local repair would not have reached the
  "zero issues" gate at `study.py:322`.
- **About 12 of the 21 reviewer issues come from the reviewer's own contract, not from the study** (judgement):
  a per-paper reading of a collection-level rule (4), a Limitation or rival hypothesis treated as a
  contradiction (5), and a status clash between the generate and review prompts (3 pure, 11 touched).
- **Three issues come from the plan text.** The paper `contribution` strings ("with length alone", "isolates")
  were copied byte-for-byte from the plan into all 6 versions and never edited, even when the reviewer named
  them.
- **Verdict on the proposed fix** (classify blocking/minor, repair only flagged statements, leave minor issues
  in the manifest): right direction, **not sufficient**. It addresses the blind rebuild only if the edit is
  applied by Python and can also edit contributions, experiments and results. It does not address the
  truncation itself, the reviewer contract, the moving goalposts, or the plan text. Section 9 lists the
  smallest additions.
- Generating about 35 propositions in one call is **not** shown to be the problem: all 6 versions passed every
  Python rule in `validate_study` on the first try.

---

## 2. Failed pilot reconstruction

### 2.1 Replay

`idea.json` + `plan.json` + `calls.jsonl` replayed through `plan_study` and `generate_knowledge(review=True)`
with `cfg.ask` = lookup by `sha256(model + "\n" + prompt)` (the key scheme of `grow/__main__.py:43`).
All 13 prompts hit their stored keys, in order, and the run ends in the same `RuntimeError`. So the prompt
reconstruction is exact, and the prompt files are unchanged since the run (versions: `plan_study 128ef5209c`,
`generate_knowledge 2f64769774`, `review_study a495961a5e`).

- `validate_study` passed for **all 6 versions** (0 failures each), so the review ran every time and every
  failure string is a reviewer issue.
- Cost of the failed stage: 12 calls (6 generate, 6 review), about 193k output tokens (139k of them thinking)
  and 169k input tokens.
- Nothing but `calls.jsonl` and the traceback survived. No study version and no per-attempt log was saved
  (`generate.py:74-75` writes `calls_log.json` only on success).

### 2.2 What the repair prompt could see

| Repair for | Previous reply (chars) | Shown | Propositions fully visible | Result rows visible | Flagged ids hidden from the repair |
|---|---|---|---|---|---|
| v2 | 21,040 | 12,000 | 16 of 34 | 0 of 11 | K19 K21 K22 K25 K32 K33 |
| v3 | 22,008 | 12,000 | 15 of 35 | 0 of 15 | K26 K27 K33 |
| v4 | 22,455 | 12,000 | 15 of 39 | 0 of 8 | K18 |
| v5 | 23,336 | 12,000 | 15 of 36 | 0 of 21 | K27 K29 K33 K35 K36 |
| v6 | 22,841 | 12,000 | 15 of 34 | 0 of 21 | K18 K20 K28 K29 K30 |

The cut lands mid-object (for example `..."status": "inferred"}, {"id": "K17", "`). Haiku noticed: the v3 reply
opens with *"The previous answer was cut off after K16, so I rebuilt the full set."*

### 2.3 Timeline

"Late" = raised on text unchanged since an earlier review that did not raise it. "Regen" = caused by the blind
rebuild of the hidden part. Classification of issues is judgement; counts of changes are confirmed.

| Ver | Props / result rows | Issues | Previous issues addressed | New issues and where they came from | Props changed but not flagged | Side damage |
|---|---|---|---|---|---|---|
| v1 | 34 / 11 | 6 | n/a | 3 involve the status clash (K04, K15, K25 = plan H1-H3 as "tested"); one of these is also real (K19 states a comparison never run) and one is also a plan mismatch (H3 vs X5 design); 3 false positives | n/a | n/a |
| v2 | 35 / 15 | 2 | 6 of 6 | 1 side effect of the repair (K33 "interaction cannot be estimated" vs the stated aim); 1 late (K13, same text as v1) | 12 or more of 20 | misreading moved C→B to C→A |
| v3 | 39 / 8 | 3 | 2 of 2 | 2 late (contribution vs K09; "PaperA has one hypothesis"); 1 nit on regenerated K18 | 17 or more of 21 | X3 and X4 lost all 7 result rows |
| v4 | 36 / 21 | 2 | 3 of 3 (contribution untouched) | 2 regen (PaperC rebuilt with "tested" hypotheses; "PaperC has no rival pair") | 31 or more of 36 | X5 redesigned (position → density) unasked; misreading moved to PaperB |
| v5 | 34 / 21 | 4 | 2 of 2 | 2 regen (K18 back to "tested"; K29); 1 late (K12, the rival that v3's review asked for, now called a contradiction); 1 per-paper rule (PaperB) | 18 or more of 23 | PaperC numbers all replaced; misreading moved back to PaperC |
| v6 | 37 / 6 | 4 | 4 of 4 | 2 late (contributions of PaperA and PaperB, unchanged since the plan); 2 regen (K31 = plan H3 verbatim as "tested", same as v1's K25; PaperC lost v5's rival hypothesis and confound limitation) | 14 or more of 21 | 15 result rows lost; PaperB and PaperC have none; misreading moved to PaperB |

Per transition (confirmed):

| | v1→v2 | v2→v3 | v3→v4 | v4→v5 | v5→v6 |
|---|---|---|---|---|---|
| Identical propositions, visible part | 14/16 | 13/15 | 3/15 | 13/15 | 13/15 |
| Identical propositions, hidden part | 0/18 | 1/20 | 0/24 | 0/21 | 0/19 |
| Same id, different type or paper | 12 | 14 | 16 | 17 | 14 |
| Relations kept / removed / added | 14/12/13 | 13/14/12 | 12/13/16 | 12/16/15 | 13/14/15 |
| Result rows byte-identical (PaperA's 6 values never changed, only their labels) | 4 of 11 | 0 of 15 | 0 of 8 | 1 of 21 | 4 of 21 |

Other observations:

- **User requirement**: kept in all 6 versions (same question, same three papers, both candidate causes).
- **Narrative**: not stable. PaperC's outcome went "significant interaction" (v1) → "cannot be estimated"
  (v2, v3) → "estimated, 0.22, full 2×2×2 table" (v4, v5) → "pattern, no numbers" (v6). PaperB's position
  result went monotone → none → middle-worst → monotone → none.
- **Fixes were lost**: v5 added an additive rival hypothesis and a confound Limitation to PaperC because v4's
  review asked. v6 rebuilt PaperC blind, lost both, and was flagged for both again.
- **Every flagged issue was addressed each round** (17 of 17, one only in part). The loop failed on new
  issues, not on unfixed ones.

---

## 3. Root causes

### Confirmed

| # | Cause | Evidence | Where |
|---|---|---|---|
| C1 | Repair sees a truncated previous answer and must return the full study, so the hidden part is regenerated from the plan | Section 2.2; 1/102 hidden vs 56/76 visible propositions unchanged; result rows 11→15→8→21→21→6 | `llm.py:95`, `llm.py:69-75` |
| C2 | Hard gate: any reviewer string fails the attempt | `fails = [f"review: {i}" ...]`; 0 of 6 reviews returned `[]` | `study.py:321-325` |
| C3 | Reviewer raises new issues on unchanged text | 6 late issues in 5 re-reviews. PaperA contribution + K09 are byte-identical in v4, v5, v6: flagged 0, 0, 1. K13 identical in v1, v2: flagged 0, 1. A "tested" Hypothesis was flagged in 7 of 12 instances | `prompts/review_study.md` (whole study, free text, every round) |
| C4 | Generate and review prompts disagree on status | Generate allows Hypothesis "tested" if an experiment tests it (`generate_knowledge.md:31`). Review rule 2 exempts only "inferred/hypothesised" (`review_study.md:12-13`). 11 of 21 issues involve a "tested" Hypothesis | both prompts; `ontology.ttl:42` |
| C5 | Review rule 6 has no scope, and Python already checks it | The review only runs after `study.py:275-278` has confirmed ≥2 Hypotheses and ≥1 Limitation. The reviewer then demanded a rival pair **per paper**, a different paper each round (A in v3, C in v4, B in v5, C in v6) | `review_study.md:18` |
| C6 | Plan `contribution` text makes outcome claims that the plan itself contradicts | PaperA: "changes with length alone". PaperB: "which PaperA could not separate". `plan.limitations[0]` says the padding design is weak. PaperC: "across the length and position conditions", "interaction predicted by H3", while X5's goal crosses only length × position and H3 names sparsity and the encoder window | `stages/plan.json`; `plan_study.md:15,22` say nothing about what a contribution or an experiment design must contain |
| C7 | Plan text is not revisable in practice | Contributions are byte-identical to the plan in 6 of 6 versions, also after the v3 review named "the paper's contribution". The plan is cached and never revisited. The reviewer never sees the plan, so it cannot tell an intended weakness from an accident | `generate_knowledge.md:4-5`, `study.py:306`, `generate.py:26` |
| C8 | No "keep the best" and no artifacts on failure | v2 and v4 had 2 issues each and were thrown away; nothing saved | `llm.py:96`, `generate.py:74-75` |
| C9 | Results can vanish unnoticed | v3 and v6 have Result propositions whose experiment has zero result rows (v6: K16, K17, K29, K32). No rule catches it | `generate_knowledge.md:53`, `validate_study` |

### Not supported by the evidence

- **"35 propositions in one call is too much for Haiku to coordinate."** All 6 versions passed every Python
  rule first time (ids, references, attributed-claim rules, derived values). Arithmetic in v4's statements
  matches the result rows. v1 had about 3 real defects, 2 of which trace to C4 and C6.
- **"Excessive Python validation."** `validate_study` produced 0 failures in 6 versions.
- **"Haiku cannot make local edits."** In the visible part it left 13 or 14 of 15 or 16 propositions
  byte-identical in 4 of 5 repairs, even though it was asked for the full answer.

### Hypotheses (need a practice run)

- H-a: with the full previous answer shown, Haiku would also keep the rest stable. Supported by the
  visible-part numbers, not tested.
- H-b: with C4 and C5 fixed, v1 would draw 2 or 3 issues instead of 6.
- H-c: fixing experiment designs (factors varied, cells with results) in the plan would remove the H3/X5 class
  of issue. One example in this run (flagged in v1 and v6).
- Minor: plan ids leak into text ("H3" in PaperC's contribution in all versions; "H1"/"H3" in statements in
  v4 to v6). They do not exist in the study and would reach the paper brief (`papers.py:258`).

---

## 4. Reviewer analysis

Issue tally over 21 issues (judgement):

| Group | Count | Issues |
|---|---|---|
| Real defect in the knowledge | 5 (+1 borderline) | R1#2 (K19), R1#5, R2#2, R5#2, R6#3; borderline R2#1 |
| Status clash only (C4) | 3 | R1#1, R4#1, R5#4 |
| Per-paper reading of rule 6 (C5) | 4 | R3#3, R4#2, R5#3, R6#4 |
| Limitation, rival or partial support treated as contradiction | 5 | R1#3, R1#4, R1#6, R3#2, R5#1 |
| Contribution text vs Limitation (C6) | 3 | R3#1, R6#1, R6#2 |

Does the reviewer keep these apart?

| Distinction | Kept? | Evidence |
|---|---|---|
| Observation vs interpretation | Partly | R2#2 rightly caught an Observation that was really an inference. R1#6 flagged an Interpretation with status "uncertain", which rule 2 exempts |
| Hypothesis vs finding | No | "tested" on a Hypothesis is read as "established" (C4) |
| Association vs causation | In intent | Rule 2 is clear for Results; it gets applied to hypotheses and hedged interpretations too |
| Unsupported vs contradicted | Rule exists, unused | Rule 4 was cited 0 times. R5#1 called a rival hypothesis "incompatible" with an interpretation |
| Limitation vs invalidity | No | A Limitation that qualifies a claim is reported as a contradiction 5 times (R1#3, R1#4, R2#1, R6#1, R6#2). The generate prompt asks for exactly this pattern (`generate_knowledge.md:51-52`) |
| Planted misreading vs accident | Yes | 0 issues on the overstated AttributedClaim in 6 reviews |
| Intended design weakness vs accident | No | The plan intends PaperA's confound (it is PaperB's reason to exist). The reviewer never sees the plan |
| Open question vs incomplete generation | No | R2#1 flagged an honest "cannot be estimated". Results with no result rows (v3, v6) were never flagged |

**Does it push studies to be conclusive?** Mostly the opposite. It asked for weaker status 3 times, more
Limitations twice, more rival hypotheses 4 times. One issue (R2#1) punished an inconclusive outcome. The
visible net effect is vaguer studies: v6 has 6 result rows and unnumbered Results where v5 had 21 rows.
A tested-and-refuted hypothesis (v4: K31 `contradicts` K29) was accepted, which is correct.

Two more contract gaps:

- Rule 1 covers "two propositions". `contribution` is not a proposition, yet 3 issues target it. Either it is
  in scope and editable, or it is out of scope.
- Output is free text (`review_study.md:22`). Python cannot check the rule kind, the targets, or whether an
  issue is a repeat.

---

## 5. Repair behavior

- The repair instruction is `base prompt + failed checks + previous[:12000] + "Return the full corrected
  answer ... Change only what the checks require"`. The model cannot obey the last sentence for content it
  was not shown.
- Result: between 20 and 36 propositions changed per round; at least 12 to 31 of them were not named by any
  issue. Ids were reused for different content (12 to 17 ids per round changed type or paper), so reviewer
  ids from one round do not mean the same thing in the next.
- Regressions come back because the hidden part is redrawn from the plan: plan H3 verbatim with status
  "tested" was flagged in v1, fixed in v2 and v3, and returned in v6.
- Each repair costs a full generation: 16k to 27k output tokens.
- The repo's own policy already says: *"Give a repair call only the failed task, rejected output, and specific
  failed checks ... keep each attempt"* (`docs/prompt-writing.md`).
- Same bug class elsewhere: `papers.py:343` cuts at 20,000 characters, and every other `ask_json` stage
  (questions, gold, verify) inherits the 12,000 cut. Not observed here because the run stopped earlier.

---

## 6. Severity policy

Severity should be set **by Python from a rule table**, not chosen by the reviewer. The reviewer returns
`kind`, `targets` and one sentence. This keeps the reviewer from softening a label after a failed repair.

| Kind | Meaning | Severity |
|---|---|---|
| contradiction | Two tested findings (Result/Observation) in one paper, or an accurate AttributedClaim and its `about` target, cannot both hold, and no Limitation or `qualifies`/`contradicts` relation explains it | blocking |
| causal_result | A Result or Observation with status "tested" states a cause the experiment does not isolate | blocking |
| tested_not_in_design | Status "tested" names a factor that the experiment's conditions never vary | blocking |
| number_mismatch | A number in a statement is not in `results` or not derivable from it | blocking (better: a Python check) |
| hypothesis_misjudged | A "hypothesised"/"uncertain" item is stated elsewhere as false or proven | blocking |
| bad_relation | `contradicts` where the source only fails to support; `supports` to a rival | blocking if either end is a Result or an AttributedClaim target, else minor |
| contribution_overclaim | Contribution states an outcome that the paper's own Limitation denies | blocking (it reaches the paper text); fix by editing the contribution |
| requirement | The study no longer answers the user's idea, or a paper relation in the plan is broken | blocking |
| redundancy, wording, optional context, term drift without change of meaning | | minor |

Not issues at all (drop in Python, do not record as minor): a Limitation that qualifies a claim; a rival
hypothesis that disagrees with another hypothesis; a Hypothesis with status "tested" that has a Result
linked by `supports`/`contradicts`; "paper X has no rival pair" when the collection check passes.

Rules:

1. An issue never changes from blocking to minor because a repair failed.
2. If a blocking issue survives the round limit and its target is **optional**, delete the target and its
   dependents, then recheck. Optional = not the `about` of an AttributedClaim that must stay, removal keeps
   6 or more propositions in the paper, 2 or more Hypotheses, 1 or more Limitation, 1 accurate
   AttributedClaim (`study.py:265-278`), and no result row depends on it.
3. Otherwise fail, with artifacts.
4. Unresolved minor issues go to the manifest with their target ids, so question generation can avoid them.

---

## 7. Recommended repair strategy

Simplest mechanism that is safe. No graph engine is needed; a prototype of the apply step is about 40 lines
and reuses `validate_study` unchanged.

**Ids.** Python owns them. Existing ids never change. A new proposition gets `max + 1`. Removed ids are not
reused.

**Edit operations** (Haiku proposes, Python applies to a copy):

| Op | Fields |
|---|---|
| `replace` | proposition id + any of `statement, scope, status, type, relations, experiment` |
| `add` | a full proposition without id |
| `remove` | proposition id; Python drops relations that point to it and refuses if an AttributedClaim is `about` it, unless that claim is removed in the same list |
| `set_contribution` | paper id + text |
| `set_experiment` | experiment id + `description`, `conditions` |
| `set_results` | experiment id + its result rows (only when an issue is about numbers) |

**Scope.** Editable = the issue's targets. Shown read-only = one hop along `relations` in both directions,
`about` links, propositions of the same experiment, that experiment with its result rows, and the paper
record. On the 21 recorded issues this context is 3 to 16 propositions (1.2k to 6.5k characters) instead of
the full 22k. Python rejects any op outside the editable set.

**After applying.** Recompute `derived`, run `validate_study`, and diff. By construction every untouched item
is byte-identical.

**Feasibility check on v6** (hand-written ops, no model): 3 `set_contribution`, 1 `replace` (K31), 2 `add`
clear all 4 final issues; `validate_study` passes; 36 of 37 propositions and all result rows are unchanged.

**Recheck.**

1. Scoped check after each repair: one call that sees the issues being fixed plus the changed items and
   their context, and answers per issue `resolved: true/false` plus any new issue among the changed items.
2. One full review at the end. It is the only place where untouched text is reviewed again.

**Convergence.**

- Log per round: open blocking, open minor, new issues, reappeared issues (same kind + same targets),
  propositions modified/added/removed, relations changed, result rows changed, tokens, accept or revert.
- Accept a candidate only if it is valid, opens no new blocking issue, lowers the open blocking count, and
  keeps required knowledge (result rows unchanged unless a `set_results` op, collection rules, the planted
  misreading stays where it was). Otherwise revert to the best study so far.
- Stop after 3 repair rounds, or at once when an issue reappears after being resolved (oscillation): then
  apply severity rule 2 or 3.
- On failure save every attempt, the issue ledger and the per-round metrics under `private/`, then raise.

**Moving goalposts.** Confirmed in this run (C3). The scoped recheck removes most of it, because untouched
text is not re-reviewed each round. For the final full review, a blocking issue on text that has not changed
since the first full review should count only if a second, single-issue check confirms it (it sees just the
cited items and the rule). This is a noise filter on the reviewer, not a downgrade: a confirmed issue still
blocks.

---

## 8. Alternatives

| | A: one call + local repair | B: richer plan, then expansion | C: one call per paper | D: small core, then enrichment |
|---|---|---|---|---|
| Coherence | Good; v1 was valid in one call | Better for design (fixes C6 at the source) | Risk: `about` links need the earlier paper's final ids, so papers must run in order | Good for the core |
| Fit for Haiku | Shown: 6 of 6 valid | Likely | Likely | Likely |
| Tokens | Lowest (repairs become small) | A little more in the plan | About the same output, 3× the prompt | More |
| Calls | 2 + small repairs | Same as A | 3 generate + reviews | 2 or more generate + reviews |
| Generalisation | Same as today | Same | Same | Same |
| Code complexity | Low (ops + ledger) | Low (prompt + a plan check) | Medium (id ranges, ordering) | Medium to high |
| Repairability | High with section 7 | High | High | High |
| Cross-paper inconsistency risk | Low | Low | Highest | Medium |
| Supported by this failure? | **Yes** (C1, C2, C8) | **Partly** (C6, C7, H-c: one plan, 3 plan-text issues, 1 design mismatch) | **No**: no cross-proposition coordination failure was seen | **Weakly**: issues do cluster on Hypothesis, Result, Limitation and contribution (0 on Method, Assumption, AttributedClaim), but nothing shows one call cannot do it |

Recommendation: **A now**, plus the small part of **B** that the evidence supports (contribution wording and
experiment factors in the plan prompt). C and D are not justified by this run.

---

## 9. Minimal remediation plan

Is the proposed fix sufficient? **No.** What it covers and what it misses:

| Proposal step | Covers | Misses |
|---|---|---|
| 1. Classify blocking/minor | C2 | C3, C4, C5: the classifier is the same noisy reviewer; out-of-contract issues would be labelled, not removed |
| 2. Repair only flagged statements | C1, if Python applies the edit | Contributions, experiments, results are not "statements" (3 of the 4 final issues touch a contribution). If it still goes through `ask_json`'s REPAIR text, the 12,000 cut returns on the second try |
| 3. Leave minor issues in the manifest | part of C8 | Needs the rule "never downgrade after a failed repair"; no best-so-far; no artifacts on failure |

Every prompt change below needs a practice run before any test run (`AGENTS.md`).

### P0: needed to unblock

| # | Change | Where |
|---|---|---|
| P0-1 | Remove the silent 12,000-character cut. Either show the whole previous answer or stop using answer-echo repair for the study | `llm.py:95` |
| P0-2 | Study repair by Python-applied ops (section 7), including `set_contribution`, `set_experiment`, `set_results`. Generate once through `ask_json` with the Python check only; review and repair in a separate loop | `study.py:312-332` (new `repair_study`, `apply_ops`), new `prompts/repair_study.md` |
| P0-3 | Structured reviewer output `{"kind", "targets", "problem"}`; Python checks that targets exist, drops out-of-contract kinds, sets severity from the table in section 6; gate on blocking only | `study.py:301-306`, `study.py:321-325`, `prompts/review_study.md:10-22` |
| P0-4 | Keep the best study; on failure save all attempts, the issue ledger and `cfg.log` | `llm.py:96`, `generate.py:74-75`, `study.py:335-340` |

### P1: structural, justified by this failure

| # | Change | Where |
|---|---|---|
| P1-1 | Scoped recheck per round, one full review at the end, accept-only-if-better, oscillation stop, 3 rounds | new loop in `study.py` |
| P1-2 | One shared definition of status in both prompts: "tested" = an experiment in this study put it to a test; the outcome is given by `supports`/`contradicts` from a Result. Rule 2 applies to Result and Observation only. Add a Python rule: a "tested" Hypothesis needs an experiment and a linked Result | `generate_knowledge.md:29-36`, `review_study.md:12-15`, `study.py:192-234` |
| P1-3 | Remove review rule 6 (Python already checks it) or state "across the whole collection". State that a Limitation that qualifies a claim is not a contradiction, and that rival hypotheses are meant to disagree | `review_study.md:11,18` |
| P1-4 | Plan prompt: a contribution says what the paper does and asks, not what it proves; no hypothesis ids in text; each experiment lists the factors it varies and holds fixed. Give the reviewer the plan's intended limitations | `plan_study.md:15,22-23`, `study.py:306` |
| P1-5 | Result guard: a Result/Observation tied to an experiment needs at least one result row for it; a repair may not change result rows without a `set_results` op | `study.py:236-248` |
| P1-6 | Same cut in the paper repair and in the other `ask_json` stages | `papers.py:343`, `llm.py:95` |

### P2: optional

- Single-issue confirmation call for late blocking findings (section 7).
- A cheap review of the plan (7k characters) before knowledge generation.
- Pass open minor issue ids to question generation so those propositions are not question targets
  (`benchmark.py`).

### P3: not now

- Per-paper generation (C), core-then-enrichment (D), an `outcome` field in the ontology.
- Small clean-ups: `cached(cfg, "study", ...)` is nested twice (`generate.py:27`, `study.py:338`);
  `cfg.retries` is mutated in place (`study.py:326-331`); the stored plan has a stray key `PaperA_note`.

---

## 10. Regression tests

Fixture: copy `idea.json`, `stages/plan.json` and `calls.jsonl` (171 KB, sha256 starts `d1b0d6b45cab1a1b`)
to `src/paperfactory/tests/kgbench/fixtures/failed_pilot_001/`. A helper parses lines 2, 4, ... 12 with
`llm.parse_json` + `study.finalize` into `studies[0..5]` and lines 3, 5, ... 13 into `reviews[0..5]`.
Key-based replay only works while the three prompts and `llm.REPAIR` are byte-identical, so new tests should
use the fixture as **data** and script `cfg.ask` by call order (as `cfg_with` in `test_study.py:51-58` does).

| # | Test | Asserts | Today |
|---|---|---|---|
| T1 | `test_repair_prompt_is_not_truncated` | With a 21,040-character first reply that fails a check, the second prompt contains the whole reply (or the stage does not echo answers at all) | fails |
| T2 | `test_fixture_versions_are_valid` | `validate_study(studies[i]) == []` for all 6 (guards the fixture and shows Python rules were not the cause) | passes |
| T3 | `test_untouched_items_survive_repair` | Loop scripted with `studies[0]`, `reviews[0]` and an op list for 2 targets: every other proposition, every result row and all ids are equal before and after | new |
| T4 | `test_apply_ops_guards` | Op outside the editable set is rejected; `remove` of an `about` target is refused unless its claim is removed too; a dangling relation fails `validate_study`; new id is `max + 1` | new |
| T5 | `test_contribution_is_editable` | `set_contribution` on `studies[5]` changes only that paper record; TTL round-trip still holds | new |
| T6 | `test_out_of_contract_issues_dropped` | A "paper has no rival pair" issue is dropped when the collection check passes; an issue with an unknown target id is rejected | new |
| T7 | `test_gate_is_blocking_only` | Minor issues do not fail the study and land in the manifest with target ids | new |
| T8 | `test_no_downgrade_after_failed_repair` | A blocking issue that survives the round limit ends in failure (or in deletion of an optional target), never in "minor" | new |
| T9 | `test_reject_repair_that_adds_blocking` | A candidate with a new blocking issue is reverted and the best study is kept | new |
| T10 | `test_oscillation_stops_loop` | An issue with the same kind and targets that reappears after being resolved stops the loop | new |
| T11 | `test_results_not_dropped` | Going from `studies[4]` (21 rows) to `studies[5]` (6 rows) without a `set_results` op is rejected; a Result tied to an experiment with no rows fails validation | new |
| T12 | `test_failure_saves_artifacts` | After a forced failure, `private/` holds every attempt, the issue ledger and the call log | new |
| T13 | `test_scoped_recheck_prompt` | The recheck prompt holds the changed propositions and their context, and no statement of an untouched, unrelated proposition | new |
| T14 | `test_bounded_calls` | A scripted worst case makes at most 1 generate + 1 review + 3 × (repair + recheck) + 1 final review | new |

`test_generate_always_bad_raises_after_retries_plus_one` and `test_make_study_review_feeds_back_and_saves`
(`test_study.py:163-178`) pin today's echo-and-regenerate behavior and will need rewriting with P0-2.

---

## 11. Remaining uncertainties

- The issue classification in section 4 is one auditor's judgement. The counts of changes, cuts and repeats
  are measured.
- One pilot, one idea, one plan. Rates such as "one late issue per review" should not be generalised.
- Not tested, because no model calls were allowed: whether Haiku writes valid ops reliably; whether showing
  the full previous answer alone would stabilise the study (H-a); how many issues the reworded review prompt
  produces (H-b); whether the confirmation call filters noise or just adds more.
- "Blocking" for contribution text is a choice. It reaches the paper through the brief (`papers.py:258,266`),
  which is why this audit treats it as blocking and fixable, not as a proposition-level contradiction.
- Whether a scoped recheck misses real cross-paper effects of an edit. The final full review is the only
  guard; if it often finds new blocking issues after repairs, the scope rule (one hop) is too narrow.
- The reviewer spends 10k to 17k thinking tokens per pass. Whether a narrower contract lowers that is unknown.

Scratch scripts used for the numbers (session-local, may be deleted):
`/tmp/claude-11026/s/139110316904/scratchpad/` (`load.py`, `replay.py`, `a1.py` to `a8.py`, `proto_ops.py`).
