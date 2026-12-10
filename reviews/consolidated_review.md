# Consolidated review: kgbench (9 Dec 2026)

Sources:
- `generalization_audit.md` (G)
- `architecture_integrity_audit.md` (A)
- `study_generation_failure_audit.md` (S)

All three were read-only. The failed pilot is preserved at `runs/kgbench/failed_pilot_001` and replays exactly from the cache (S: 13/13 prompt hashes match).

## Answer to the main question

**Neither yet.** We have a generator that has never finished a run, not even on its home example. It is not hardcoded by keyword: the topic comes from the idea. It is hardcoded by **shape**. Every collection is pushed into the dev example's form:
- a finding plus two competing causal hypotheses;
- experiments of the form system × collection × metric → one float;
- a limitation that blocks the causal claim;
- exactly one overstated citation.

Ideas A, B and E fit. C bends. D and F pass only by inventing filler (G). The study-stage failure is mostly our own bug, not Haiku's limits (S, A).

## Findings

Status: C = confirmed (reproduced or measured), S = suspected.

### P0: fundamentally broken

| # | Finding | Where | Evidence | Minimal fix | Test | Status |
|---|---|---|---|---|---|---|
| 1 | Repair prompt cuts the previous answer to 12,000 chars. Studies are 21–23k, so each "repair" sees K01–K16 and no results, and rebuilds the rest from the plan. 1 of 102 hidden propositions survived across repairs. Results went 11→15→8→21→21→6. | `llm.py:95` (same cut `papers.py:343`) | S, A, G: replay plus diff of 6 versions; Haiku itself wrote "previous answer was cut off after K16" | Send the full previous answer, in every `ask_json` stage | Repair prompt contains the last proposition and the results of a 22k reply | C |
| 2 | Study repair is a full regeneration with a zero-issue LLM gate. The reviewer raised new issues on unchanged text in 4 of 5 re-reviews (moving goalposts). Every flagged issue was fixed each round (17/17); the loop failed on new ones. | `study.py:313-325`, `review_study.md` | S | Structured repair ops applied by Python (see plan step 2). Gate only on blocking, contract-defined issues. Re-review only changed items, plus one final full pass. | Replay v6 + 6 ops: 36/37 propositions byte-identical, the 4 final issues gone | C |
| 3 | Reviewer contract creates false issues. About 12 of 21 issues come from: rule 6 read per paper (Python already checks it collection-wide); a limitation or rival hypothesis reported as a contradiction; "tested Hypothesis" allowed by the generate prompt but treated as a finding by review. | `review_study.md:11,18`, `generate_knowledge.md:47-48` | S (one auditor's reading) | One shared status definition in both prompts; drop rule 6; reviewer gets the plan and the intended deviation | Fixture with a legitimate limitation plus a rival hypothesis gets no blocking issue (mocked) | C/S |
| 4 | Plan text is unrepairable and conflicts with required content. A contribution like "isolates the effect of length alone" was copied byte-for-byte into 6/6 versions. 3 of the 4 final issues touch it. | `plan_study.md:14,22`, `study.py` | S, A, G | Plan prompt: a contribution says what a paper *does*, not what it proves. Add a `set_contribution` repair op. | — | C |
| 5 | Nothing is saved on failure, and a rerun replays the same failure from the cache forever. | `generate.py:74-75`, `grow/__main__.py:43-47` | A | Save all attempts, the issue ledger and the best version on failure; cache bypass flag per stage | Failure test writes `stages/attempts/*.json` | C |
| 6 | Tables are wrong: metric ignored (recall values under an nDCG caption), Δ sign flipped versus its label, all-pairs differences (8 results → 28 Δ). The test is a tautology. | `papers.py:41,49,51`, `study.py:116`, `test_papers.py:65` | A, G on the pilot draft | One table per (experiment, metric); Δ only versus a declared baseline, label = computation | Pilot draft v6 renders with matching captions and signs | C |

### P1: serious

| # | Finding | Where | Evidence | Minimal fix | Status |
|---|---|---|---|---|---|
| 7 | Ledger keyed by proposition id only, so the true finding (in its own paper) is overwritten by the citing paper's judgement. The planted misreading is sent to repair as "changed". `brief.deviations` is never read. | `annotations.py:165-168`, `papers.py:189,261` | Key by (paper, proposition). Judge an AttributedClaim against its attributed statement only in the citing paper. | C (mock) |
| 8 | Causal template is mandatory: two competing hypotheses, a blocking limitation and one overstated citation are required. A taxonomy study (F) fails or gets filler. | `study.py:75-77,275-278`, `generate_knowledge.md`, `review_study.md:18` | Replace with "at least one open point or disagreement between papers". Misreading optional, kind varies (`plan.options`). | C |
| 9 | Measurement schema is system × collection × metric → float only. Rejects annotator groups, taxonomies and word-valued outcomes. | `study.py:26,236-248`, `papers.py:53,79` | Results: `subject` (any entity), nullable collection, `value` number or short text; free entity kinds | C |
| 10 | Closed vocabularies miss common science: types Definition / Contribution / ResearchQuestion; statuses established / refuted / inconclusive; relations replicates / failsToReplicate / competesWith. | `study.py:19-24`, `ontology.ttl` | Add these few. No other ontology growth. | C |
| 11 | Blind validation cannot reject: "could not answer" and "disagree twice" are flags only, and `select` ignores flags. The closed-book check is nominal (its prompt tells the model to abstain). | `validation.py:184,198`, `benchmark.py:271-288`, `closed_book.md` | Disagree after retry → reject (or review list). Closed-book prompt asks for a best guess; compare checks it against gold. | C (mock) |
| 12 | Gold rests on planned meaning, not on the page: ledger `meaning` = planned statement, "partial" counts as verified, nothing checks that quotes entail it. | `annotations.py:111`, `benchmark.py:15` | Store the verifier's paraphrase of what the quote says; exclude partial from gold; derive fidelity verdicts by code from `fidelity` | C |
| 13 | Graph edges unused: relations, designs and entity descriptions never reach the writer. Cross-paper links are 1–2 of ~27. Study not checked against plan (2 papers would pass). | `papers.py:178,309-315` | Put relations and experiment designs in briefs; check study papers = plan papers | C |
| 14 | Stage cache keyed by name only, so a changed prompt or upstream stage reuses stale output. The README resume claim is false. | `llm.py:99-107` | Key = hash(prompt versions + inputs); downstream invalidates | C |
| 15 | Failed stages still look valid: unrepaired papers pass, contradicted knowledge and material unplanned claims are only counted, and infra errors are logged as bad gold. | `papers.py:408`, `annotations.py:246`, `generate.py:72`, `benchmark.py:245` | Material unplanned or contradicted knowledge → reject that paper or question; manifest `status: failed` | C |
| 16 | `idea.options` dropped (CLI sends `{}`); `question_opportunities` unused | `generate.py:89` | `--options` JSON carried into brief, paper and question prompts | C |
| 17 | Private-id filter blocks normal science words ("proposition", "H1", "E5"; argument-mining briefs crash) | `papers.py:15`, `benchmark.py:83` | Filter built from the actual ids of this study, case-sensitive | C |

### P2: important

| # | Finding | Fix |
|---|---|---|
| 18 | Numbers above 20, percentages and p-values are banned unless planted, so dataset papers can't state statistics (`papers.py:94`) | Allow counts declared in the study; still check published values |
| 19 | The "was X tested" regex rejects normal method questions, and surviving ones always answer "no" (shortcut) (`benchmark.py:98-101`) | Drop the regex; rely on the gold evidence rule |
| 20 | `papers_needed` is the union of alternatives, which inflates multi-paper counts; string qualifications get split into chars (`benchmark.py:194,264`) | Use the minimal sufficient set; type check |
| 21 | One writing outline for all paper kinds; experimental third paper labelled "synthesis" (relaxed checks) | Outline per kind; kind must match its content |
| 22 | compare makes 8 judgements in one call; retry leaks which papers hold the answer (`validation.py:149`) | Split into 2 small calls; retry with all papers |
| 23 | Crash paths: only ValueError caught; no stage names in calls.jsonl; no tests for llm.py or generate.py; no model guard | Catch TypeError/KeyError in check; log stage; guard `haiku` in model id |
| 24 | study.ttl is write-only; `stages/study.json` is the real source (CONTRACT wrong) | Load the study from study.ttl downstream, or state that JSON is canonical |

### P3: optional

- Cost: 13 calls, 173k in / 196k out tokens, 72% of output was thinking. Set a lower effort for review calls.
- REFERENCES.md overstates adoption. Only these are in the code:
  - knowledge first;
  - brief before paper;
  - aspect↔span map;
  - three verdicts.
- Per-paper generation (S option C) and core-then-enrich (D) are not justified by this run.
- Dev-idea phrases in example questions (`generate_questions.md:34,36`, `blind_answer.md:19`); all fixtures retrieval-shaped.

## Conflicts resolved

1. **What to do with review issues left after repairs.**
   - G: make the review advisory after 2 rounds.
   - S: never downgrade; delete the optional claim and its dependents, else fail.
   - **Choose S.** It matches the brief: no unresolved scientific error passes by lowering its severity. Minor (contract-defined) issues go to the manifest.
2. **Targeted repair vs regenerate.** All three agree the truncation bug is the main cause. **Do both**: fix the cut first, and add ops. With the cut fixed, full regeneration still rewrites unchanged text, and S measured that ops keep 36/37 unchanged.
3. **Gold by model vs by code.** A flags the old AGENTS.md rule; the rule is now updated (semantic gold by Haiku). **Resolution:** verdicts that the study already fixes (citation fidelity, numbers) come from code; explanations come from Haiku.
4. **Bigger architecture** (per-paper generation, core-then-enrich). **Rejected for now:** all 6 drafts passed every Python check, so size is not the problem (S).

## Minimal implementation plan (nothing done yet)

| Step | Change | Fixes | Tested against |
|---|---|---|---|
| 1 | Remove char cuts; save attempts, issue ledger and best version on failure; content-hash stage cache; catch check crashes | 1, 5, 14, 23 | failed_pilot_001 replay (mock), new failure test |
| 2 | Study repair ops (`replace/add/remove_proposition`, `set_relation`, `set_contribution`, `set_experiment`, `set_results`) applied by Python. Untouched items byte-identical. Accept only if blocking issues do not increase. Max 3 rounds, stop on oscillation. | 2, 4 | Replay v6 with hand ops; scripted mock loop |
| 3 | Reviewer: structured `{kind, targets, blocking}`, kinds from a fixed table, Python sets severity. Gets the plan and intended deviations. Shared status definitions. Drop rule 6. Re-review changed items plus a final full pass. | 3, 4 | Mock fixtures (legit limitation, rival hypothesis) |
| 4 | Loosen shape: drop the mandatory 2 hypotheses / blocking limitation / single overstated citation; schema subject/text values; add 3 types, 3 statuses, 3 relations; id filter from real ids; options carried through | 8, 9, 10, 16, 17 | Hand-written study F (taxonomy) and D pass validate + briefs (mock) |
| 5 | Tables per metric with baseline Δ; ledger keyed by (paper, prop); blind/closed-book can reject; gold excludes partial; fidelity verdict by code; failures block | 6, 7, 11, 12, 15 | Pilot draft table test; ledger mock; validation mock |

Then the practice run (prompt changes require one, per AGENTS.md):
1. First on the legal idea, as the baseline versus failed_pilot_001.
2. Then one non-experimental idea (F, taxonomy) to test the shape claim.

P2 items follow after the pilot.
