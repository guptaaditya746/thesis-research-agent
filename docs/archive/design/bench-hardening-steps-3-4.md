# Benchmark hardening, steps 3 + 4: harder evidence, realistic papers (design, 25 Nov 2026)

Status: proposal for review. No code changed, no model called. Steps 1–2 (gold fix, hard traps) are done
(branch `bench-quality-1-2`). Writer model for the pilot: Claude Haiku (`configs/haiku/`), as Aditya chose.

## Why one run for both steps

Step 3 (how each fact is stated) and step 4 (what the paper is like) both change the writer's brief and both need a
new paper text. One writing run per paper is cheaper and gives one final version of each paper (one set per domain).

## Baseline and targets (from the 25 Nov report; re-measured with the same code on the pilot)

| Metric | Now | Target |
|---|---|---|
| Number facts with name + value in one row or sentence ("local") | 100% | ≤ 60% |
| Lookup/effect gold rows found by word match (Sugawara-style) | 60–100% | ≤ 40% |
| Self-BLEU-4 across papers of a field | 0.50–0.53 | ≤ 0.40 |
| Papers sharing the most common layout | 51–56% | ≤ 20% |
| Leak phrases ("neighbouring", "hypothetical", "one of the main findings" ...) | 12+ files per field | 0 |
| Hard absent candidates (planned empty cells) | 0 | ≥ 8 per field |
| Each planned difficulty level realised (code check + verifier) | – | ≥ 80% per level |

## 1. Difficulty level per fact (step 3)

`plan.py` gives each planted fact a placement today: section, a random "form", abstract yes/no. The form is never
checked. It becomes a **level**, drawn with fixed shares, and every level has a code check after writing.

| Level | Share | What the writer gets | Check (code; verifier where a model must read) |
|---|---|---|---|
| plain | 20% | state it in one sentence, own words | tagger span names subject and object |
| paraphrased | 20% | state it without the field's relation words (no "found a benefit of") | span found, none of the pack's relation words in it |
| spread | 20% | name the study in one section; give its finding in another, referring back ("this trial") | span in the planned second section, without the subject's name; separate verifier confirms the reference |
| table+text | 20% (numbers) | label or unit in the text, value only in a table; or the value in another unit (weeks → months, made by `quant.py`) | value (converted by code) in a table cell; its label not in that table's header |
| contradictory | 20% | a second paper reports a different value or direction, on purpose | both papers state their own value; both rows in `facts.jsonl`; gold keeps both (step 1 code) |

Also:
- **Numbers may live in the text.** Today every number is forced into a table because the number check reads
  tables. The check (`repair.fact_check`) is extended to text spans, with the row id kept in the plan only.
- **Planned empty cells.** 1–2 cells per setup table are printed as "NR" or "–". The seed records them as
  `reported: false`, so `pfbench --add-hard` can finally build hard absents (the number's column is in the paper,
  only this study's cell is empty).
- **No pre-computed answers.** Sentences like "the decision with the most claimants is …" are banned (pattern
  check), so best/trend need a comparison.

## 2. Realistic, varied papers (step 4)

- **One final paper per plan.** Each v1 twin is merged into its partner: one plan with the facts of both, one plain
  ID; the seed value wins. v2/v3 papers stay separate (their numbers conflict on purpose).
- **Layouts:** keep the donor outlines (`forms.py`, 125 real layouts per field). The v1 papers never used them,
  which is where the shared layout comes from.
- **Primary reports:** a new paper kind where the paper's own study is one world study (open work item 1 in
  `services/paper-factory/AGENTS.md`). Methods take real detail from the world's attributes (size, design,
  follow-up, dose or setting), so methods are no longer thin.
- **Real limitations:** code writes 2–4 limitation points from the paper's own numbers (small n, open label, short
  follow-up, single site); the outline requires a Limitations section that uses them.
- **Spin papers (~20%):** for a paper whose main finding is "no effect", the plan asks the abstract and conclusion
  to stress a favourable trend; the seed records `spin: true` and the true finding. A verifier checks that the
  results section still states the numbers correctly. Gold does not change; a system must read the numbers, not
  the conclusion.
- **Leak checker:** a fixed phrase list, checked by code, with one repair before failing: "neighbouring", "one of
  the main findings", "hypothetical", "fictitious", "invented", "not recomputed", "runs no new experiment",
  "list-like", "in our own words", plus any brief wording copied verbatim (8+ words).

## 3. Pilot and acceptance

- 3 papers per field (12 in all), Haiku, about $0.60 at the 24 Nov rates. Planned levels and spin are spread so
  each level appears at least 3 times per field.
- Accept the generator for the full run when: every check above holds on the pilot; a fable reviewer (same brief
  as the 25 Nov review) finds no high-severity leak or gold error; prompts follow `docs/prompt-writing.md`
  (one task per call, examples, separate verifier, versioned prompts).
- Full run afterwards: about 164 papers, roughly $8–10 and 6–8 hours at parallel 8. Then `pfbench --keep-questions`
  and `--add-hard` keep and extend the questions (step 5 rewords them).

## Decisions (Aditya, 25 Nov 2026)

1. Rewrite **all** papers with the new generator (one quality level). Facts and IDs are kept; the old texts stay in
   git history.
2. Spin papers: 20%.
3. Primary reports in this round, for about a third of the papers.
