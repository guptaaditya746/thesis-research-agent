# Quality review: runs/kgbench/simplified_legal_002

Date: 9 Dec 2026. Scope: artifacts only (3 papers, 19 released questions, gold, ledger, world, validation records).
No code reviewed, nothing edited, no model calls. Each finding is marked **[V]** (verified against the text or by
arithmetic) or **[I]** (impression, a judgment call).

## Verdict

**Fit with fixes.** The papers are sound: no material integrity defect found. The questions are mostly natural.
The gold is factually right but **not minimal**: 12 of 19 golds ask for more than the question asks, and one
(Q16) asks for too little. That would lower the score of short, correct answers, so it must be fixed before the
set is used to compare systems.

Counts: **4 material defects** (all in the gold), **14 minor defects** (6 papers, 3 questions, 5 gold/records).

## What I checked

- Read all three papers in full; compared every number, design size, status and promised contribution with
  `private/study.json`. **[V]**
- Re-computed all 104 ledger records: every quote equals the paper text at its recorded offsets, and all three
  document hashes match. **[V]**
- Read all 19 gold entries with every evidence quote resolved (39 required propositions, 28 essential
  qualifications, 30 optional items). **[V]**
- Read `validation.json` (blind answers, comparisons, judge notes, closed-book answers), `review_queue.json`,
  `integrity.json`, `world_review.json`, `manifest.json`, `audit.md`.

## 1. Papers

### Sound **[V]**

- All 10 measurements and 4 differences match the world (4.0 %, 0.71, 0.42/0.81, 0.88/0.90, 0.44/0.79, 0.31/0.46;
  differences 0.39, 0.02, 0.35, 0.15). Sizes match (120; 74 + 46; 55 + 19 + 46).
- All 7 promised contributions are delivered (A: definition, 10 % threshold, measured share; B: comparison,
  dilution explanation; C: anchored/scattered distinction, scheme measured on both subsets).
- Statuses are kept: the dilution account stays a hypothesis in B; "window scoring cannot combine distant clauses"
  stays an inference in C; "cross-clause reasoning must be learned" stays a hypothesis in C.
- Chronology is right: A (2024) cites nothing, B (2025) cites A, C (2026) cites A and B. Titles and years match.
- The three issues in `integrity.json` are really repaired in the public text (B's last Discussion paragraph; C's
  abstract and conclusion now say "suggest, though they do not establish"; C's Section 3 and 6 now agree on the
  window score versus the document-level score).
- No invented finding. The 4 % median and the 74/120 localized share are consistent with each other.

### Minor defects

- **P-1 [V] Baseline numbers do not pool.** C says its 55 anchored + 19 scattered queries "together account for
  the 74 localized queries in the earlier study" and uses the document-level retriever. Its values 0.44 and 0.31
  pool to (55 x 0.44 + 19 x 0.31) / 74 = 0.407 (at most 0.412 with rounding). B reports 0.42 for the same 74
  queries. They only agree if recall is averaged over documents with unequal counts per query, which no paper says.
- **P-2 [V arithmetic, I severity] The new method is below the old one, and C never says so.** C's hybrid pools to
  (55 x 0.79 + 19 x 0.46) / 74 = 0.705 on the 74 localized queries. B's passage-level max pooling reached 0.81 on
  those queries. C cites B's 0.81, proposes almost the same idea (best window plus a document score), and compares
  only with the document-level baseline. A real reviewer would ask for that comparison. Not a contradiction, and
  gold Q23 handles it correctly ("reported only against that baseline").
- **P-3 [V, conditional] Pairs became queries.** A annotates "120 query-document pairs"; B and C speak of "120
  queries". If each query has one relevant opinion, recall at 10 must be k/n: 0.88 and 0.90 on 46, 0.79 on 55, and
  0.31 and 0.46 on 19 are then impossible values (0.42, 0.81, 0.44 are possible). Fine only if queries have several
  relevant documents, which B hints at ("each query has relevant documents") but A does not.
- **P-4 [V] Two attribution slips.** B Section 2: "The earlier study applied the criterion to 120 query-document
  pairs". A says the opposite: "The paper does not report ... the number of pairs below the ten percent threshold".
  C Section 2 and 4 speak of "the 74 localized queries of/in the earlier study" where the nearby referent is the span
  annotation study (A); the 74/46 split is B's.
- **P-5 [V] Formatting and wording.** C's Table 1 is fused into the text: the caption sits inside a sentence and the
  last row ends "| 0.150 |. On the 55 anchored queries, ...". C Section 1: "may still rank the opinion highly when
  the relevant passage is a small share" says the opposite of what is meant. B writes "Table T1".
- **P-6 [I] Thin realism.** No outside reference at all (A: "the reference list is empty"); no named model, court,
  corpus or passage length; one-cell tables; "about four percent" printed as "4.000". Coherent, but schematic.

Two world link notes are not realised in the text (A never "sketches" that localized relevance takes forms; C never
re-tests B's gap, although the link says "validates"). Harmless, because no paper claims either. **[V]**

## 2. Questions

Overall natural and answerable. No private id, no paper title, no leaked number in any released question. **[V]**

Minor defects:

- **Q-1 [V] Redundancy.** Many questions need the same facts. Required or essential in several golds: 0.42/0.81
  (Q06, Q07, Q10, Q23); 0.79/0.44 (Q17, Q18, Q21, Q23); 0.46/0.31 or 0.15 (Q18, Q19, Q21, Q23); "only 19 queries"
  (Q15, Q18, Q19, Q21, Q23); "cross-clause hypothesis untested" (Q18, Q20, Q21, Q22). Five of the eight Paper C
  questions (Q18 to Q22) circle one result. Roughly 11 to 12 separate information needs, not 19. **[I]** for the count.
- **Q-2 [V/I] Weak or partly guessable items.**
  - Q26 restates one limitation sentence of A; the answer is "might change, direction unknown". Little is tested.
  - The closed-book run (no papers) already covered Q04 AP2, Q11 AP1, Q15 AP1 and Q19 AP1 in full. These answers
    are common sense for the field.
  - Q09 asks "What controls are needed" (a general, should-question) but the gold lists what one study did.
  - Q17 says "window-based indexes of short overlapping token spans". This hides that the system is a hybrid, and
    then the gold demands an essential note to correct the question's own wording.
  - Q21 states the finding it asks about ("a smaller retrieval gain on ... scattered relevance").
- **Q-3 [V] Label slips.** Q23 is "claim_verification" with verdict `insufficient_support`, but it is a "what
  evidence exists" question with no claim. Q10, Q21, Q26 also have "not settled" answers but verdict null. Q18 is
  "synthesis" from one paper (the pipeline flags this itself). Q17 has no `unjustified_conclusions`.

Coverage note (not a defect): no released question on the diffuse result (0.88/0.90), on the definition and 10 %
threshold, or on citation fidelity (all three candidates rejected or queued). Only Q23 needs two papers.

## 3. Gold, question by question

Facts in all 19 reference answers agree with the papers. **[V]** The problems are what is required and what
the cited quotes can carry.

| Q | Gold correct | Minimal | Finding |
|---|---|---|---|
| Q02 | yes | no | Essential 2 ("reports only the median, no spread") is not needed for "typically". |
| Q03 | yes | yes | Fine. |
| Q04 | yes | yes | Fine. AP2 lists four ways courts differ; a judge may demand all four. |
| Q05 | yes | no | AP4 (the value 0.710) is a result; the question asks for the procedure. Essential (transfer caveat) is not about the procedure. |
| Q06 | yes | no | Essential 2 ("no confidence intervals") is not needed. Q07 does not require it for the same fact. |
| Q07 | yes | yes | Fine. Here "one embedding model" is optional, in Q06 it is essential: inconsistent. |
| Q09 | yes | no | AP2 ("same 120 queries") is never named as a control; its evidence is a table caption (E056). |
| Q10 | yes | no | AP1 demands 0.42 and 0.81; the question is about model dependence. Its first evidence set (E055) has no numbers. |
| Q11 | yes | no | The two essentials say the same thing (capacity cannot be separated / cannot be ruled out). |
| Q15 | partly | no | Essential is unsupported and off target, see M-4. |
| Q16 | incomplete | - | Misses the second approach, see M-3. |
| Q17 | yes | no | Three essentials for one number lookup; "one court system" and "only 128 tokens tested" are optional context. |
| Q18 | yes | yes | Optional item 2 is mislabelled, see G-1. |
| Q19 | yes | no | AP2 demands 0.46, 0.31 and 0.150; the question asks how reliable the estimates are. |
| Q20 | yes | yes | Fine. Second evidence set of AP1 (E091 + E092) lacks the "best single window" part. |
| Q21 | yes | no | AP2 demands the gains 0.150 and 0.350; essential 1 repeats AP1. |
| Q22 | yes | no | AP2 ("the only related support is design-level ...") goes beyond a yes/no evidence check. |
| Q23 | yes | no | Four essentials; 1 and 2 both say "one embedding model". Essential 3 (baseline only) is right and important. |
| Q26 | yes | yes | Fine as gold; the question is weak (Q-2). |

### Material defects (must fix)

- **M-1 [V] Required propositions the question does not ask for.** Q05 AP4, Q09 AP2, Q10 AP1 (numbers), Q19 AP2,
  Q21 AP2, Q22 AP2. Proof from the run's own records: the blind reader, who had all three papers, gave a correct
  answer and still missed each of these items (`validation.json`, coverage "no", for Q10 "partly"; in Q05 it also
  missed AP2, which is fair to require). The one gold repair was told this for Q09, Q19, Q21, Q22 and returned
  the gold unchanged (checked: `gold_before` equals the final gold). Under the stated standard ("gold lists what the
  question asks; caveats optional") these belong in `optional_context`. Effect: 6 of 19 questions cannot be fully
  met by a correct, to-the-point answer.
- **M-2 [V list, I threshold] Essential qualifications that are not essential.** The contract says a qualification
  is essential "only when leaving it out makes the answer misleading or fails the question". By that test 8 of 28
  fail: Q02 no. 2, Q05 no. 1, Q06 no. 2, Q11 (one of two duplicates), Q17 no. 2 and no. 3, Q21 no. 1 (repeats AP1),
  Q23 no. 2 (repeats no. 1). The same finding also gets different essentials in different questions (Q06 vs Q07).
  Effect: verbose answers that list every caveat are rewarded; short correct answers are marked incomplete.
- **M-3 [V] Q16 gold is incomplete.** The question asks for "indexing approaches" (plural). The papers hold two:
  B's passage-level max pooling ("embeds passages separately ... scored by its best-matching passage", 0.81 on
  localized queries) and C's chunk-aware hybrid. The gold requires only C's, puts B's in `optional_context`, and
  records `papers_options: [["PaperC"]]`, `min_papers: 1`. An answer naming only the hybrid gets full marks though
  it misses the better-performing approach. Fix: require both, or reword the question to the chunk-aware scheme.
- **M-4 [V] Q15 essential qualification is not carried by its evidence.** Text: "The distinction is proposed by one
  study, and the scattered subset contains only 19 queries, so the distinction is supported only tentatively."
  Its only evidence, E084, reads: "The results suggest, though they do not establish, that anchored and scattered
  localized relevance may be worth treating as separate problems." No "19 queries", no "one study". It also moves
  the caution from "worth treating as separate problems" (a retrieval claim) onto the definition itself, which the
  paper simply proposes. And the question asks only which property separates the kinds, so the item is not
  essential. By the pipeline's own rule (unsupported gold goes to repair or the queue) this should not have passed.

### Minor gold and record defects

- **G-1 [V] Q18 optional item 2 mixes two statements.** It says the reason "that window scoring cannot combine
  evidence from distant clauses, is offered as a hypothesis". In C that is an inference from the design ("we draw
  an inference"); the hypothesis is the different claim that cross-clause reasoning "must" be learned. The cited
  quote E118 is the second claim. Q20 states the status correctly, so Q18 and Q20 disagree.
- **G-2 [V] Other quotes that do not carry their item.** Q26 optional 2 ("0.710 ... computed on boundary overlap")
  cites E022, "The value is the basis for describing agreement as substantial." Q19 optional 3 ("so the proportions
  do not generalize") cites only E121, which lacks that clause. Q06 optional 3 turns E032 "The cost has not been
  measured in legal text" into "the earlier span study had not measured the cost".
- **G-3 [V] E106 is a broken span.** Because of P-5 the record starts with a table row ("| chunk-aware hybrid
  retriever (19 scattered queries) | – | 0.460 | – | 0.150 |. On the 55 anchored queries, ...") and runs five
  sentences. It backs Q17 AP1, Q18 AP1 (its only set) and Q21 AP2. The fact is inside, but the span is not minimal.
- **G-4 [V] Restatements are not accepted as evidence.** B Section 2 and C Section 1 restate the 4 % median and
  0.710; C Section 1 restates 0.42/0.81. Gold for Q02, Q03, Q07 lists only the source paper's passages and
  `papers_options` of one paper. No gold entry has the planned `acceptable_alternatives` field. A system that
  quotes the restating paper could be scored as citing wrong evidence.
- **G-5 [V] Record hygiene.** `private/failure_details.json` (20:37) says budget 1,000,000 was exceeded
  (spent 1,017,866) while `manifest.json` (20:46) says status "ok" with budget 1,200,000: a stale file from an
  earlier attempt. Manifest `git_describe` ends in "-dirty" but `git_dirty` is false.

## 4. Fitness as a development benchmark

Good:

- Papers pass every integrity check I ran; the ledger is exact; public files are clean.
- The pipeline's own filters worked: 5 candidates rejected, 3 queued (Q12, Q25, Q27), none released.
- Earlier run `simplified_legal_001` failed at integrity (invented findings, numeric inconsistency in A, an
  unresolved issue in B). This run has none of those. Clear progress on the paper side.
- Status distinctions (measured / inferred / hypothesised / not tested) are real and testable here: Q10, Q11, Q20,
  Q21, Q22, Q23 probe them.

Limits:

- Gold over-asks (M-1, M-2). Scores from this gold would measure caveat-listing as much as correctness.
- 18 of 19 questions need one paper; about a third of the items are near-duplicates (Q-1).
- Closed-book answers get the gist of several items (Q-2). Only number questions truly need the papers.
- All checks that passed these golds were Haiku calls on Haiku output. Their agreement did not catch M-1 to M-4.

### Must fix before use (material)

1. M-1: move the six over-asked required propositions to optional context (Q05, Q09, Q10, Q19, Q21, Q22).
2. M-2: demote the eight non-essential qualifications (Q02, Q05, Q06, Q11, Q17 x2, Q21, Q23).
3. M-3: complete or reword Q16.
4. M-4: drop or re-evidence the Q15 essential qualification.

### Should fix (minor)

P-1 to P-6 (papers; P-5 also repairs G-3), Q-1 to Q-3 (questions), G-1 to G-5 (gold and records). The most useful:
fix C's fused table and re-cut E106; correct Q18 optional 2; accept restating passages as alternative evidence;
drop one of each near-duplicate pair (Q06/Q07, Q20/Q22, Q19/Q21) or reword them to ask different things.

## Confidence

High for everything marked [V]: I read the quoted text and re-ran the arithmetic and the span check. The split
"material vs minor" for M-1 and M-2 depends on how the scorer uses required and essential items; if essentials
are only reported and not scored, M-2 drops to minor. P-2, P-6 and the "11 to 12 needs" count are judgments.
I did not test any answering system on this set.
