# Batching quality check (kgbench validation, curated_fixture_b run4)

Question: batching the validation calls (blind 5/call, compare 5/call, judge 4/call) halved the cost (about $0.22 in
run3 to $0.11 in run4) with equal keep counts (22/22). Does it also keep the quality? Small check, 7 questions.
Model `claude-haiku-5-5` only; no source file under `src/` was edited. Scripts: `/tmp/claude-11026/s/139110316904/scratchpad/{run_single.py,iso.py,leak.py}`; raw outputs in `/tmp/claude-11026/s/139110316904/scratchpad/work/`.

## Method

- Batched side: the outputs recorded in run4 (`private/attempts/*`, first attempt of each blind / compare / judge call).
- Single side: the same functions (`blind_answers`, `judge_many`, `compare_many` in `kgbench/validation.py`) with
  `size=1`, through the kgbench `Config`/`make_ask` wrapper (new cache, so every call was real and counted). Same
  papers (`public/papers`), same question text, same gold (`stages/qf_gold.json`, the gold that went into validation) and
  the same ledger/passages, same `effort=low`, `retries=0`.
- Sample (7, not 8, to stay under the token budget; each has 3 to 4 batch-mates): Q01 conceptual, Q05 methodology,
  Q07 contradiction/uncertainty, Q10 claim verification, Q11 citation fidelity (2 papers), Q13 synthesis, Q19 synthesis.
  I avoided the four questions whose gold was repaired (Q06, Q08, Q14, Q16): their first-round batched judge saw an
  older gold that is no longer on disk.
- Steps compared: blind answer (verdict, content, quotes), judge (3 booleans), and compare (coverage per required
  proposition) run on the new single answers. Because a compare difference could come from the answer or from the compare
  batching, I also re-ran single compare on the batched answers for the three questions that differed (Q05, Q13, Q19).
- Leakage: deterministic term overlap (details below) plus reading the flagged cases.

## Results

### Judge (7 items x 3 booleans = 21 values)
Agreement 20/21 (95%). One flip: Q05 `qualifications_needed_kept` True (batched) -> False (single). The single
note is concrete (the paragraph says the non-established claims "would require empirical testing, which the authors do
not offer", and that caveat is missing from the essential qualifications), so it is plausibly a real catch, not noise.
`unambiguous` and `gold_supported_by_passages` agreed 7/7. Batched notes were shorter or empty; single notes were more specific.

### Blind answers
| Q | batched verdict | single verdict | content | quotes (batched / single, found in text) |
|---|---|---|---|---|
| Q01 | null | null | same 3 gold points both ways | 3 / 3, all found |
| Q05 | null | null | single gives the two-step procedure in more detail; same limits | 2 / 4 |
| Q07 | null | null | same conclusion (unresolved), same three papers | 3 / 3 |
| Q10 | supported | supported | batched opens "Yes", single "Only partly"; same figure (0.710) and same caveat | 2 / 3 |
| Q11 | supported | supported | same | 2 / 4 |
| Q13 | null | null | same idea; single stresses multi-category disagreements | 3 / 3 |
| Q19 | null | null | batched answers via PaperC proposals, single via the boundary inference plus proposals; same three proposals | 4 / 5 |

- Verdict field: 7/7 agree. Quotes found in the papers: batched 19/19, single 25/25 (and 0 exact shared quotes in
  Q01, Q07, Q11: different, but valid, passages chosen).
- Single answers were longer (748 vs 640 words in total, about +17%) and gave 25 vs 19 quotes: one question per call
  gives somewhat fuller answers. Nothing wrong was found in either; the one wording difference worth noting is Q10
  ("Yes" vs "Only partly").

### Compare (coverage of 19 required propositions)
| Q | batched coverage | single coverage (on single answer) | single compare on the batched answer |
|---|---|---|---|
| Q01 | yes yes yes | yes yes yes | not run |
| Q05 | partly partly yes yes | yes yes yes yes | partly partly partly yes, contradicts_gold=True |
| Q07 | yes partly | yes partly | not run |
| Q10 | yes | yes | not run |
| Q11 | yes | yes | not run |
| Q13 | partly yes partly yes | no yes yes partly | partly yes partly yes (identical to batched) |
| Q19 | yes yes yes partly | yes yes partly partly | yes yes yes partly (identical to batched) |

- Proposition-level agreement batched vs single: 13/19 (68%); but 3 of the 6 differences (Q13, Q19) come from the
  different answer, not from compare batching (the single compare on the batched answers reproduced the batched compare
  exactly for Q13 and Q19). For Q05 the same batched answer got a different judgement (partly,partly,partly,yes plus
  contradicts_gold=True) from a single compare, so compare is noisy even without batching.
- Question-level flags (`disagrees`, `full`): 5/7 identical. Q05: batched not-full, single full. Q13: batched agrees,
  single `disagrees` (a "no" on AP1). In run4 these only set flags (`blind_partial_coverage`, `blind_incomplete`); none
  of the 7 would change its keep status.

### Cross-item leakage
- Test: for each batched answer i, terms (words of 4+ letters minus stop words, and numbers) of the other
  questions j in its batch that are not in i's own question, i's gold, or i's own quoted passages, but do appear in
  i's answer. Only question texts are in the blind prompt (no gold, no other answers), so those are the only leakage
  path. Run on all 22 batched answers (not just the sample).
- Control 1: same test against questions of other batches (they never shared a call). Flag rate per (answer, other
  question) pair: in-batch 13.4% (11/82) vs out-of-batch 18.7% (71/380). In-batch is not higher, so the flags are
  generic vocabulary, not leakage.
- Control 2: the 7 single-call answers (cannot leak) are flagged 5/7 with 8 pairs, similar to batched 9/22 with 11 pairs.
- Reading the 11 flagged pairs: terms are generic ("single", "query", "results", "places", "among", "relation",
  "says", "readings", "rule", "boundary", "overlap"). The only case worth a note: Q22's answer uses the paper title
  "Competing Cuts", which Q22's text does not mention but Q21's (same batch) does. The title is in the papers the
  model was given and Q22 asks about the finding on boundaries, so this is likely benign, but one cannot exclude it from
  one example. No numeric value, no gold-specific claim, and no fact that only another question mentions was found in
  any answer.

## Token and cost accounting (this check)
- New tokens (real calls, in = input + cache write + cache read; 24 calls): 256,826 in + 16,125 out = 272,951
  (13.6k of the input were cache reads). Cost reported by the CLI: $0.056. Budget 300k: respected.
- Replayed (free cache hits, not counted): 7 blind calls re-read when I re-ran the script after fixing the ledger
  path: 155,719 in + 5,781 out.
- For scale, run4 batched (all 22 questions): blind 9 calls 165.7k tokens $0.035; judge 10 calls 125.6k tokens $0.030;
  compare 24 calls 155.2k tokens $0.033 (the batched blind call alone costs about 22.6k tokens per call, so single calls
  cost about 22.6k per question vs about 7.5k per question batched).

## Conclusion (honest)
- No evidence of cross-item leakage: in-batch overlap is not above the out-of-batch baseline and the flagged terms are generic.
- Judge: 20/21 agree; one flip (Q05 qualifications), where the single call looks more careful. Batching may let some
  missing-caveat verdicts through; this affects flags/repairs, not keep counts.
- Blind answers: verdicts 7/7 equal; content equivalent, single answers a bit fuller (+17% words, more quotes).
- Compare coverage: 68% agreement at proposition level; about half of the differences come from different answers and
  at least one (Q05) from ordinary single-call noise. I did not measure single-vs-single repeat noise, so I cannot say
  how much of the remaining difference is batching.
- Bottom line: no sign that batching harms the keep decision or leaks content, and the cost saving is real. It is a
  weak, not a strong, result: 7 questions, one run per condition, no repeat-noise baseline, and the effect on the
  coverage flags (Q05, Q13) shows batched and single can give different flags. Suggested follow-up if it matters: repeat
  the single-call arm twice to measure noise, and spot-check the judge on gold with missing caveats.
- Side finding (unrelated to batching): run4 `validated.json` lists Q17 and Q18 as kept, but `private/gold.json` has no
  gold for them (20 entries; `stages/qf_gold.json` has 22). Worth checking.
