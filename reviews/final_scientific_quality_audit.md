# Final scientific-quality audit — kgbench collections

Reviewer: independent read-only review, 9 Dec 2026. No model calls were made. Nothing was edited except this file.

Collections reviewed

- **A.** `runs/kgbench/curated_fixture_b/run4` — knowledge-guided papers, human-approved, automatic questions and gold. This is a **manually curated integration fixture**, not an automatic collection.
- **B.** `runs/kgbench/baseline_practice_001` — simple paper-first baseline, practice run on a development idea.
- Question style only: `runs/kgbench/curated_fixture_b/questions_practice_v3/private/candidates.json`.

**Status caveat.** No fully automatic knowledge-guided collection has completed yet. Everything below is evidence about a curated fixture and a baseline practice run. It is not evidence about what the automatic knowledge-guided pipeline produces end to end.

Passage references in Part 1 are `paper:Lnn` = line number in the public markdown file (public files carry no passage ids).

---

## Part 1 — Blind step (written before opening any `private/` file)

Only `public/README.md`, `public/papers/*.md` and `public/questions.json` of each collection were read for this part.

### 1.1 Collection A — papers: coherence and naturalness (blind)

Three papers: A "Drawing the Lines" (conceptual taxonomy, 2027), B "Competing Cuts" (annotation comparison, 2028), C "Overlap as Evidence" (critique + case study).

Coherent overall, and unusually careful about what is established vs inferred. But several things would stop a real reviewer:

1. **A taxonomy with no categories.** Paper A promises "categories, the rules that separate them, and the rules for overlap ... stated explicitly" (paper_a:L5) but only ever defines two *kinds* of ambiguity (L31). No category is named, so "the finer category" (L47) has nothing to refer to: no hierarchy of categories is defined.
2. **Empirical paper with no reportable data.** Paper B gives agreement rates to three decimals (0.710, 0.480, paper_b:L43-52) but never says how many queries, how many annotators, what the alternative taxonomies are, or what their categories are (L25: "We do not reproduce their full category sets"). The rate cannot be interpreted or reproduced.
3. **One incoherent comparison in B.** paper_b:L67: "alternative taxonomy 1 both agreed more and left fewer queries unplaced than the alternative taxonomy 2 did in its own measures" — but 0.120 is the *reference* taxonomy's unplaced share; no unplaced share for alternative 2 is reported anywhere. The sentence compares a number that does not exist.
4. **B contradicts itself on the annotator design.** L35: same group means "differences between schemes are not confounded with differences between annotators". L87: "we cannot separate the effect of the scheme from the effect of the people applying it".
5. **C's headline result is not supported by its own method.** C says the failure of the overlap rule for mixed readings is "established in the case study" (paper_c:L51). But the case study only looked at recording practice, and found each item carries one label so "overlapping intents are not recorded at all" (L59). A setting that does not record overlap cannot show how an overlap rule behaves on mixed readings. The argument in L49 is purely conceptual. C also calls the mixed case "a common form of overlap" (L51) while stating it "does not attempt to measure how often" (L43).
6. **"Contradicts" is too strong.** A's rule is a prescription, and A itself left open "whether a third pattern is common enough to require its own rule" (paper_a:L57). C's result shows the rule is *incomplete*, which answers A's open question; it does not contradict a claim A made.
7. **Citation drift across papers.**
   - A says independent readings "*may* belong to more than one category" (paper_a:L47). B L11 and C L25 report it as "*assigns* ... to more than one category".
   - B marks "most disagreements come from boundaries" as an inference that "goes somewhat beyond the evidence" (paper_b:L56). C reports it as B's "further finding" (paper_c:L31) and "That paper reports that..." (L69).
8. **Naturalness.** Heavy repetition (each result is restated 4-6 times), no numbers of any kind in A and C, no external references (paper_a:L77 "No earlier papers are cited" although the paper speaks of "the surveyed taxonomies"), and status tags that read like a ledger leaking into prose ("This is an established observation", "We infer", "The critique is proposed here as a method rather than established as a finding", paper_c:L39). Placeholder names ("alternative taxonomy 1", "one organisational setting") and odd table headers ("| Subject | shared ambiguous query set |"). Reads as a careful template, not as a paper.

### 1.2 Collection B — papers: coherence and naturalness (blind)

Three papers: A "Which Textual Cues..." (experiment, 2019), B "How Readers Explain..." (think-aloud, 2021), C "Credibility Without Identity" (conceptual, 2024).

Much more natural to read: concrete designs, sample sizes, tables, quotes, real limitations. But the numbers and the timeline do not hold together:

1. **Time travel.** The 2019 paper discusses and cites the 2021 and 2024 papers, and cites itself (baseline paper_a:L5, L86-88, L100-104). A's discussion already summarises B's and C's main points.
2. **Circular attribution.** A says C "argues that our finding ... cannot be explained by cue salience alone" (paper_a:L88). C treats that same claim as something already attached to the 2019 study and says "We agree" (paper_c:L72). Neither is the origin.
3. **Arithmetic contradictions inside A.**
   - Overall specificity effect 0.81 (L51) but the two cells of Table 1 give +1.18 and +1.61 (L57-58); the marginal effect should be about 1.4.
   - Extremity penalty among specific reviews: text says 0.12 (L64); Table 1 gives 5.30 − 5.02 = 0.28.
   - Design is 2×3×2×2 = 24 cells; 618 completers gives about 26 per cell; text says "between 36 and 42 completed responses per cell" (L41).
4. **Unsupported headline claim.** A's abstract says the specificity effect "was largest for reviews that described concrete, checkable events" (L5). Checkability is not a factor in the design (L33) and no result reports it. B (L11) and C (L11, L25, L56) repeat it as a 2019 finding, and C builds its "first prediction" on it.
5. **B's taxonomy does not match its own table.** Text lists "claims that readers judged could in principle be checked" as a cue type (paper_b:L45); the table has no such row and has "Extreme rating without explanation" instead (L56).
6. **Smaller slips in B.** Spelling "always as a negative" (L94) vs 94% in the table (L58). "71%" is described as share of *credible* judgments in the abstract (L5) but as share of all judgments in the table header (L51). Length "rarely mentioned" (22%) vs spelling prominently cited (27%) — a five-point gap carries the whole "divergence" story. Table 2 compares an effect size with a mention rate ("effect larger than mention rate", L87). B says no reader saw two versions of the same underlying text across twelve reviews (L29), but the 2019 experiment had a single base review (paper_a:L37).

### 1.3 Blind answers — Collection A (14 questions)

| Q | My answer from the papers | Passages I needed | Ambiguity / other valid answers |
|---|---|---|---|
| Q01 | A category boundary is a rule that decides which category a query falls under by testing the query's readings. Classification is by the relation among readings so that the category does not depend on surface form, length or topic: same wording can land in different categories if readings differ, same-topic queries in the same one if readings are structured alike. A rule-defined category can be applied to a new query by doing the test; an example-defined one cannot. | paper_a:L27, L29 | The paper never gives an explicit "because" for rejecting surface form; the "why" is a reconstruction from L27 (consequences) and L29 (applicability). Either is a valid answer. |
| Q03 | Two conditions must both hold: plausibility (a reasonable searcher could intend each reading) and divergence (choosing one reading changes what is shown). The definition is kept narrow "so that the categories have a clear object". Excluded: merely possible readings; queries whose plausible readings retrieve the same pages ("ambiguous in a weak sense only"). | paper_a:L21 | Sessions of several queries are also excluded (L23): a valid extra, should not be required. |
| Q04 | Nested → finer category, because the finer category captures the more specific structure and the coarser one would discard information; allowing both would double-count. Independent → may sit in several, because each reading gives a correct placement and forcing one would hide a real ambiguity. Principle: match classification to the logical relation among readings. Caveat: depends on a nesting test that needs judgement. | paper_a:L47, L49 | Caveat is optional. |
| Q06 | Rules are stated for text queries only (not image, voice, mixed-modality) and have not been checked against organisational practice. Scope also excludes specialised search (legal, enterprise), query sessions, and weakly ambiguous queries. | paper_a:L55; also L19, L21, L23 | **Two valid answer sets.** "Boundary and overlap rules" points to L55; "kinds of queries and settings ... leaves outside" points equally to L19/L23. "Organisational practice" is "not checked", not "left outside". Gold must accept both. |
| Q07 | Not shown; still unresolved. The proposing paper says the rule is coherent by argument only. The comparison paper explicitly did not test it. The later critique reports that, in one organisational setting, the rule does not hold for queries with partly nested and partly independent readings; this is one setting and the general question stays open. | paper_a:L57 (or L51); paper_b:L75; paper_c:L51, L79/L83 | "Unresolved" alone (from A) is a valid concise answer. "Shown to fail for the mixed case in one setting" is also valid. A gold that requires all three papers would punish the concise answer. |
| Q08 | One shared set: otherwise differences in placement could not be told apart from differences in material. One annotator group: differences between schemes are not confounded with differences between annotators. Cost: cannot say how results change under another group. | paper_b:L33, L35 (L87 for cost) | "What does that design allow the comparison to separate?" could also be read as "category-caused vs boundary-caused disagreement" (L15) — which the paper says it *cannot* separate (L56, L91). Ambiguous. |
| Q10 | Yes, on this material: alternative 1 agrees at 0.710 (vs 0.480 for alternative 2), "most but not all". The caveat (one annotator group, limited query set) restricts this to a finding about this set and this group, not a general property of the schemes. | paper_b:L43 (or Table 1), L85 | Extra valid qualifications: agreement is measured against the reference, not a neutral standard (L37); unplaced queries affect the rate (L67). |
| Q11 | Largely yes. B says independent readings → more than one category, nested → finer category, and that the rule is untested. Minor drift: A says independent readings "may" belong to several categories; B L11 says the rule "assigns" them to several; B L23 restores "may/permits". | paper_a:L47; paper_b:L11, L23 | "Fair" and "fair with a small overstatement" are both defensible. |
| Q14 | Two candidate reasons: (1) the reference rules are narrower than the alternative's, so some queries fall outside every category; (2) annotators found the reference rules harder to apply to some queries. Neither is established; annotators' reasons were not recorded in enough detail; the cause is open. (0.120 vs 0.090.) | paper_b:L79 (L58 for the figures) | None. Clean question. |
| Q15 | The critique says yes: it contradicts the rule's treatment of independent and nested readings as two separate, self-contained cases, because the mixed case shows the two treatments are not exhaustive — in one setting. It relates to the boundary finding as a specific instance: the overlap rule is a boundary rule, and the comparison located disagreement at boundaries. | paper_c:L51, L55, L31 (or paper_b:L56) | **Alternative valid answer:** "not strictly a contradiction — it shows the rule is incomplete, which paper A left open (paper_a:L57)". Also the question calls the boundary claim a "finding"; in B it is an inference (L56). Answerable from C alone. |
| Q16 | A two-treatment rule sends every query to one treatment. For a mixed query: if nesting governs, the query goes to the finer category and the independent reading is lost; if independence governs, it sits in several categories and the nesting is ignored. Either way something the rule was built to keep is lost, so a third treatment is needed. Its content is not derived; this is an inference from one setting. | paper_c:L49, L53 | None. |
| Q20 | No evidence. It is an untested hypothesis. A test would compare labelling reliability across category granularities, in several settings. | paper_c:L73, L85 | None. |
| Q21 | Yes. C says B reports an unplaced share, does not establish the reason, treats the cause as open, and lists the same two possibilities (narrower rules; harder to apply). That matches B. C then adds its own suggestion (a rule that cannot handle mixed readings would also leave queries unplaced) but does not attribute it to B. | paper_c:L33; paper_b:L79 | None. |
| Q19 | (1) Let an item carry more than one intent label; (2) record the reading structure (which readings are nested, which independent); (3) add a third treatment for mixed readings and let indexes store it. Reason: the design problem lies at boundaries, so represent boundary cases instead of forcing one category. Untested proposal. | paper_c:L69, L71 | Premise ("come from boundaries rather than categories") is an inference in B (L56), stated as a finding in the question. Answerable from C alone. |

### 1.4 Blind answers — Collection B (14 questions)

| Q | My answer from the papers | Passages I needed | Ambiguity / other valid answers |
|---|---|---|---|
| Q01 | Keep the core claims fixed and change only the feature: specific versions add concrete details (dish, plating, time), vague versions replace them with general evaluative statements of the same valence. Between-subjects random assignment to one cell (no carry-over); length varied with sentences that add no factual claims; two raters checked the materials; linear model with all two-way interactions plus ordinal robustness check. | baseline paper_a:L13, L33, L37, L45 | "Which design choices" is open-ended: any 2-3 of these is a valid answer. |
| Q03 | Good match for specificity (large effect; event detail cited in 71% of judgments) and rating extremity including its dependence on detail. Poor match for length (measurable non-linear effect, named in 22%) and spelling (named in 27%, small inconsistent effect). | paper_b:L79-96 (Table 2) | Answerable from B alone, because B restates A's effects. |
| Q04 | Specificity: up (0.81 overall). Extreme rating: down, but only for vague reviews (−0.71; about zero for specific ones). Length: up from short to medium (+0.34), flat from medium to long. Spelling errors: down, small (0.19), provisional. | paper_a:L51, L64, L68, L72 | None. |
| Q05 | Nine cue types in four families. Share of judgments citing each: concrete event detail 71%, named specifics 48%, rating-text mismatch 39%, unexplained extreme rating 33%, spelling/grammar 27%, emotional intensity 26%, perceived length 22%, hedging/balance 18%, explicit motive/relationship 9%. | paper_b:L45, Table 1 (L51-61) | "Kinds" = four families or nine types? Text taxonomy and table disagree on one type. |
| Q07 | Poorly. Length had a measurable non-linear effect (medium > short by 0.34; long no better) but was named in only 22% of judgments, split about evenly between up and down. | paper_b:L94 + Table 2; paper_a:L68 | A itself says the length effect is small and unreliable (L68), so "influential but seldom named" overstates. |
| Q09 | It assumes a "stable reader": the reader responds to a feature the same way whatever else they believe about the reviewer, so weights belong to the reader population. Pressure: the interactions in the 2019 experiment — extreme ratings hurt only without detail; the specificity effect differs by condition. | paper_c:L21-25; paper_a:L64, L76 | C also uses the 2021 citation/effect gap (L27), but the question says "experimental results". Answerable from C alone (C restates A). |
| Q11 | An extreme rating lowers credibility when the review is vague (4.12 → 3.41, −0.71) and barely at all when it is specific (CI includes zero). Seen the other way, detail helps more under an extreme rating (+1.61 vs +1.18). This is the only robust interaction. | paper_a:L57-64, L76 | Text says 0.12, table implies 0.28. |
| Q12 | The papers *assert* that the specificity effect is largest for concrete, checkable events, and C explains it (a checkable detail exposes a fabricator). But the experiment never manipulated or reported checkability. The only data touching it: readers hesitate over named specifics ("a dish name could be made up"). | paper_a:L5 (abstract only); paper_c:L56; paper_b:L63 | **The honest answer is "claimed, not shown".** A gold that states the claim as a result rests on an unsupported paper claim. |
| Q17 | Only proposed, none used: tell some participants that the platform screens for paid reviews (manipulate the reader's prior about the reviewer). | paper_c:L74 | "Platform known to be used for promotion" (L70) is a thought example, not a manipulation. |
| Q19 | 2.45 (1,412 mentions / 576 judgments). | paper_b:L47 | None. Pure lookup. |
| Q22 | Short, medium, long; the stimuli were 40-160 words. Medium beats short (+0.34); long does not beat medium (−0.05, CI −0.27 to 0.17). No evidence that more length keeps helping. Longer reviews than the materials are untested. | paper_a:L68, L92; paper_b:L29 | Word range comes only from B: a real cross-paper join. "Short/medium/long" alone is a valid answer from A. |
| Q27 | Largely accurate (four features, 640 participants, direction of each effect). Weak points: it repeats "largest for checkable events", which A's results do not show; it calls length "influential" though A calls the effect small and unreliable. | paper_b:L11, L15, L94-96; paper_a:L68, L72 | "Yes" and "yes, with mild overstatement" both defensible. |
| Q28 | Fair about the data: A itself says a pure salience account does not readily predict the specificity × extremity interaction. Not established: the "actual customer" inference is C's interpretation; A did not measure it and says it cannot adjudicate; C admits its predictions were made with the findings in view. | paper_c:L72, L56, L66; paper_a:L84, L88 | The question's premise is tangled: A attributes the claim to C, C attributes it to the 2019 study. A alone already contains C's argument (L88). |
| Q29 | Partly. B itself says readers treat detail as evidence about the reviewer's experience, which supports the "presence" half. The "motives" half goes beyond B: explicit motive was cited in 9% of judgments, and B warns that reports capture "what was said, not what was thought". | paper_c:L64, L37; paper_b:L102, L104 | "Fair as a proposed reinterpretation" also defensible. |

### 1.5 Blind first impression of the questions

- **Collection A:** 13 of 20 questions start with "... a proposed taxonomy of ambiguous search intents" or restate the answer's structure in the question (Q07, Q14, Q15, Q16). They read as "explain this paragraph" prompts. Only Q07 and Q20 sound like something a researcher asks before reading.
- **Collection B:** noticeably more natural (Q04, Q11, Q12, Q17, Q22 are real literature questions). Q19 is a pure number lookup. Q27-Q29 name paper titles and embed the claim to check.
- In both, the three "does paper X fairly describe paper Y" questions are a fixed template.

*End of blind step. Everything below was written after opening `private/`.*

---

## Part 2 — After opening `private/`

Files read: `gold.json`, `ledger.json`, `validated.json`, `validation.json`, `validation.md`, `review_queue.json`, `manifest.json`, `study.json`, `stages/qf_gold.json`, `stages/qf_candidates.json`, `stages/validated.json` (both collections); `questions_practice_v3/private/candidates.json` and `gold_review.json`; the fixture `input/README.md` and `curate.py`; the decision code in `services/paper-factory/src/paperfactory/kgbench/validation.py`, `benchmark.py`, `generate.py`, `audit.py` (read only).

Evidence ids (`E…`) and passage ids (`P…`) below are those of the ledger in `private/stages/validated.json` (see P1-7 for why not `private/ledger.json`).

### 2.1 My blind answers against the reference answers

I never disagreed with a reference answer on the core fact. What differs is what the gold *requires*.

| | Collection A (14 questions) | Collection B (14 questions) |
|---|---|---|
| Required propositions my concise answer covers | about 37 of 41 (90%) | about 35 of 39 (90%) |
| "Essential qualifications" my answer covers | about 10 of 18 (55%) | about 8 of 23 (35%) |
| Reference answer I consider debatable | Q07, Q11, Q15 | Q12, Q22 |
| Question I found ambiguous, gold picks one reading | Q06, Q08 | Q05 |

Haiku's own blind reader (with the papers open) shows the same picture: it fully covers 44 of 58 required propositions in A (76%) and 33 of 52 in B (63%) (`validation.json`, `per_question[*].comparison.coverage`). So a competent reader with the papers in front of them still loses a quarter to a third of the propositions. That is a property of the gold, not of the reader.

Where I differ, item by item:

- **A-Q07** — gold requires AP2 ("the rule would have to be examined against collections ... annotated", E042) and makes the comparison paper's and the case study's evidence *optional*. My answer gave the state across all three papers and missed AP2. Haiku's blind answer also only partly covers AP2. The reference answer speaks only from paper A's viewpoint, although paper C is the only paper with evidence from practice.
- **A-Q08** — gold AP3 ("placements can be compared query by query", E049) is not needed to answer; I and Haiku's blind answer both missed it. Gold then requires AP2 (E048, "not confounded with differences between annotators") *and* a qualification (E050, "cannot separate the effect of the scheme from the effect of the people applying it"). These two sentences contradict each other (see P1-4).
- **A-Q11** — gold says "Yes", evidence is only the faithful sentence B:P046 ("may belong"). It does not use B's other sentence (paper_b:L11, "its overlap rule *assigns* a query with independent readings to more than one category"). The gold's own list of unjustified conclusions includes "The overlap rule forces every query with independent readings into several categories", which is close to what paper_b:L11 says. My "largely yes, with a small drift" is compatible, but a stricter "not entirely" would be scored wrong.
- **A-Q15** — my alternative reading ("not strictly a contradiction: the two-case rule is incomplete") is exactly what Haiku's *closed-book* answer said, and the comparison marked it `contradicts_gold: true` (`validation.json`, Q15 `closed_book.comparison`). Paper A itself anticipated a third pattern (paper_a:L57).
- **A-Q20** — correct concise answer is "no evidence; test = compare reliability across granularities in several settings". Gold additionally requires AP2 ("consistent with the single-label observation ... offered as motivation not basis") and two qualifications (mechanism untested; qualitative study cannot decide). A complete, correct answer scores 2 of 5 units.
- **B-Q12** — gold AP1: "In the controlled experiment, the effect of specific language on credibility was largest for reviews describing concrete, checkable events" (E036, the abstract). The experiment has no checkability factor and reports no such result. My blind answer "claimed, not shown" conflicts with a required proposition.
- **B-Q22** — the question asks "over what range of review lengths". The only numeric range in the corpus is paper_b:L29 (40-160 words, stimuli taken from the 2019 set). Gold is single-paper (A) and does not contain it.
- **B-Q11** — fully answerable from the experiment alone; gold adds a required AP2 from the think-aloud paper (E077, E078) and so labels the question 2-paper. The actual numbers are optional.
- **B-Q19** — answer is "2.45". Gold adds an essential qualification "from a single think-aloud study of 48 readers judging restaurant reviews" (E103), which the question wording already says.

### 2.2 Findings

Severity: **P0** blocks a headline claim. **P1** biases the measurement and should be fixed before any test run. **P2** should be fixed. **P3** minor.

Counts: **P0 1 · P1 9 · P2 9 · P3 4.**

#### P0

**P0-1. Nothing here can support a claim about the knowledge-guided generator, or a comparison with the baseline.**
- No fully automatic knowledge-guided collection has completed. Collection A is hand-curated (`runs/kgbench/curated_fixture_b/input/README.md`: "Not an automatically generated collection and not evidence that the generator works").
- The two collections also differ in the question path. A's questions were written from knowledge items (one target `K..` per question, `stages/qf_candidates.json`), then all 22 were rewritten by the gold call because every one failed `standalone` and `referent_clear` (`stages/qf_gold.json`, `revisions`: 22 of 22 revised). B's questions were written from the papers and 3 of 29 were revised.
- Different idea, different topic type (A has 4 numbers in the whole corpus, B has dozens).
- So any A-versus-B difference below is a description of these two artifacts, not of the two methods.

#### P1

**P1-1. Gold is not minimal: it penalises correct concise answers.**
- A: mean 2.9 required propositions + 1.4 essential qualifications per question; B: 2.6 + 1.8. B has no question without an essential qualification.
- Worst cases: A-Q19 (4 propositions + 4 qualifications), A-Q22 (3 + 4), B-Q04 (4 + 3), B-Q22 (2 + 3).
- Propositions that are not needed to answer: A-Q07/AP2, A-Q08/AP3, A-Q20/AP2, A-Q01/AP3 (rule-vs-example, not the surface-vs-readings contrast asked), B-Q01/AP3 (requires the figure 0.81 and its CI in a question about design), A-Q16/AP0 (restates the question's own premise).
- Qualifications that are not essential to the question: A-Q01 ("test may be a judgement"), A-Q08 ("agreement is against the reference, not a neutral standard"), A-Q20 (both), B-Q19, B-Q05 (both), B-Q04 (single restaurant review).
- The same two caveats are "essential" in four questions each: E058 in A-Q09, Q13, Q19, Q22; E063 in A-Q10, Q13, Q19, Q22. In B, E018 is essential in four questions and E072 in four.
- A-Q10 has two essential qualifications that say the same thing (E063 and E064).
- The pipeline already knows: `qualifications_incomplete` is raised on 3 of 22 (A) and 9 of 25 (B), `blind_partial_coverage` on 10 and 14. Neither flag changes anything.

**P1-2. Cross-paper dependence is mostly not genuine. Later papers summarise earlier ones, so one paper is enough.**
- A: 13 of 20 released questions are single-paper by the gold's own label. Of the 7 two-paper ones, 3 are the citation-fidelity template (Q11, Q12, Q21).
- The other four: Q16 is flagged `single_paper_sufficient` (paper C alone covers YYYY) yet keeps `min_papers: 2`; Q15 and Q19 are `cross_paper_inconclusive` (paper C alone: YYpp); Q13 is the only `needed_to_answer: yes`, and paper B alone covers pYYY — its missing part is restated in paper_b:L73 ("The cited paper took this route and argued that its boundaries and overlap rules are coherent") and L11.
- Q22 is in category `synthesis`, `min_papers: 1`, flagged `synthesis_single_paper`, and still carries qualifications that need paper B (E058, E063, E132).
- Cause in the papers: paper_c §2 restates A's rule (L23-27) and B's findings (L31-33) in full; paper_b §2 restates A's rule (L21-23). Evidence set alternatives confirm it: A-Q14 lists C:P058/P059 as OR-alternatives for what "the comparison offers".
- B: Q03 (paper B alone: YppY) and Q09 (paper C alone: YYp) are restatement cases. Q11 is made two-paper by a corroboration proposition. Genuine cases: Q17 (absence across three designs) and Q07 (the 0.34 figure is only in A). So about 2 of 20.
- AND-sets do not show multi-passage reasoning either: in A, 21 of 33 multi-item sets are adjacent sentences of one paragraph (e.g. Q02/AP1 = E009 "The first is interpretive ambiguity." AND E010 "Here the competing readings address different needs."). Only 5 are cross-paper, and 4 of those are citation-fidelity.

**P1-3. Answer leakage in the question wording (Collection A).**
- Closed-book Haiku (no papers) fully covers 16 of 58 required propositions in A (28%), against 7 of 52 in B (13%).
- For Q04, Q07 and Q08 the closed-book coverage equals the open-book coverage (YYp, Yp, YYn). For Q15 closed-book is YpYY — better than open-book (YYpp).
- Only one question (Q17, not released) is flagged `guessable`, because the flag needs 100% coverage (`validation.py:379-381`).
- Wording that hands over the answer: Q07 states the whole overlap rule; Q15 states the failure and the boundary conclusion; Q16 "why can an overlap rule with only two treatments not represent such a query"; Q03 "only when its readings are both plausible and would lead to different results"; Q14 states the result and asks for the two reasons.
- Because every result in A is hedged the same way, "unresolved / one setting / goes beyond the evidence" is guessable too (Q07, Q17).

**P1-4. Retained questions rest on paper claims that are unsupported, contradictory or wrong.**
- A-Q15/AP1, A-Q16 (and unreleased Q17): evidence E085 "Our result, *established in the case study*, is that the overlap rule does not hold ..." (C:P089). The case study observed single-label recording in which "overlapping intents are not recorded" (C:P105-106); it cannot observe how the rule behaves on mixed readings. In `study.json` this is K26, type `Result`, status `established`, design X3, relation `contradicts K08`.
- A-Q08: gold requires both E048 (B:P071) and E050 (B:P160), which contradict each other.
- B-Q09/AP2, B-Q12/AP1, B-Q27/AP2 require E036 ("the effect was largest for reviews that described concrete, checkable events"), an abstract-only claim with no factor and no result behind it. B-Q24/AP2 uses E086 ("This is why the 2019 study's effect is largest for checkable events").
- B-Q03/AP3 requires "always as a negative" (E026); the paper's own table says 94% (paper_b:L58).
- B-Q07/AP3 requires "length's effect is larger than its mention rate" (E052), a comparison of a scale difference with a percentage. Paper A calls the length effect small and "not reliably present in every condition" (E035).
- B-Q01/AP3 requires the overall effect 0.81 (E007); Table 1 of the same paper gives +1.18 and +1.61 (paper_a:L57-58).

**P1-5. Status inflation and citation drift run from the study into the questions and the gold, and the citation-fidelity questions do not catch them.**
- Paper B marks "most disagreements come from boundaries" as an inference that "goes somewhat beyond the evidence" (K16 `inferred`; B:P105-106). Paper C reports it as B's "further finding" (paper_c:L31, L69). The released questions then say "the finding that disagreements ... come from category boundaries" (A-Q15, Q19, Q22). A-Q15/AP3 states it without the hedge; A-Q22/AP1 uses C's inflated sentence (E128) as evidence.
- "May belong to more than one category" (K08; A:P095) becomes "assigns ... to more than one category" in K19 and K32, both stored with `fidelity: accurate` in `study.json`, and in paper_b:L11 and paper_c:L25.
- All four attributed claims in A's study are `accurate`, so all three citation-fidelity questions have verdict `supported`. The category has no negative case in A, and a constant "yes, fairly" answers it. The two real distortions above are never asked about.
- B is better here: Q28 and Q29 have verdict `insufficient_support` with a sensible split ("fair about the data, mechanism not established").

**P1-6. Baseline paper A is anachronistic and numerically inconsistent, and the gold uses those parts.**
- The 2019 paper discusses and cites the 2021 and 2024 papers and itself (paper_a:L5, L86-88, L100-104). The study's link notes were written into the earliest paper.
- 5 of 20 gold entries cite evidence from that passage: Q07 and Q15 (E054), Q12 and Q16 (E084), Q28 (E128, E130, E084). Q28 judges whether the 2024 paper is fair to the 2019 paper using the 2019 paper's own comments on the 2024 paper — circular.
- Numbers: 0.81 vs +1.18/+1.61; 0.12 vs 5.30 − 5.02 = 0.28; 618 completers over 24 cells vs "between 36 and 42 completed responses per cell". B-Q11's optional context quotes both 0.12 and the table values.
- No traceability: B's `manifest.json` counts `designs: 0, measurements: 0`. Every number was free-written by the model. This is expected for a paper-first baseline, but it means the repository rule on number traceability cannot be met by this arm.

**P1-7. Released gold points to evidence that is not in the released ledger.**
- A: 43 evidence references in 16 of 20 questions (30 in essential qualifications, 13 in optional context) are missing from `private/ledger.json` (86 records; the stage ledger has 132). Example: A-Q01's qualification cites E008, which exists only in `private/stages/validated.json`.
- B: 50 references in 20 of 20 questions (29 + 21); `ledger.json` has 70 of 134 records.
- The current `generate.py:151-156` keeps qualification and optional evidence, and `audit.py:204-225` checks them, so these two runs appear to predate that fix. They should be re-exported and re-audited before anything is built on them.

**P1-8. Evidence sets are incomplete and the evidence unit is too small.**
- The papers restate each result four to six times: "0.710" appears 5 times in paper B, "partly nested and partly independent" 6 times in paper C, "one annotator group" 10 times, "one organisational setting" 9 times.
- The gold gives alternatives for 5 of 58 required propositions in A and 1 of 52 in B. A-Q10/AP1 accepts only B:P082+P083; A-Q15/AP1 accepts only C:P089. A system that cites the abstract, limitations or conclusion sentence cites valid evidence and gets no credit.
- Passages are single sentences, so some evidence does not entail its item alone: E089 "This qualifies the result on mixed readings." for A-Q15's qualification "established only in one organisational setting"; E001 "We use the term category boundary for such a rule." (A-Q01/AP1); E133 "The nine cue types fell into four families." for B-Q29/AP3 ("the think-aloud study groups its cues by type of feature").

**P1-9. Validation filters nothing.**
- 51 candidates across both runs: 0 rejected. The judge returned `unambiguous: true` for all 51 and `gold_supported_by_passages: true` for 48.
- A: 22 of 22 kept, 15 of them flagged, review queue empty. Q15 carries three flags (`blind_partial_coverage`, `blind_quotes_not_found`, `cross_paper_inconclusive`) and is released.
- By design flags are diagnostics (`validation.py:366-384`), but then nothing gates leakage, single-paper sufficiency or over-qualification.
- The question self-review has the same problem: `natural: true` for 21 of 22 (A) and 28 of 29 (B).

#### P2

**P2-1. Defensible alternative answers are scored as contradictions.** A-Q15 (above). B-Q12 ("claimed, not shown"). The gold has `unjustified_conclusions` but no field for *acceptable alternative answers*.

**P2-2. Ambiguous questions pass the judge.**
- A-Q06: "boundary and overlap rules" points to text-only + organisational practice (A:P110-112); "kinds of queries and settings" points to specialised search and sessions (A:P031-042). Gold requires all four. The judge said `qualifications_needed_kept: false`; the question was kept.
- A-Q08: "what does that design allow the comparison to separate" — scheme from material and annotators, or categories from boundaries (which the paper says it cannot separate).
- B-Q05: "kinds" = four families or nine types; gold requires three of the nine rows (39, 33, 27) and leaves the second most cited cue (named specifics, 48%) optional.
- v3-Q09 after rewrite: "what share of those queries is left without any category?" no longer says which taxonomy; 0.120 (gold) and 0.090 are both valid.

**P2-3. Gold is incomplete relative to the corpus.** A-Q07 (the only evidence from practice is optional); B-Q22 (word range only in paper B).

**P2-4. Do rejected and queued questions show systematic rejection of challenging reasoning?** Weak signal, small numbers, not from blind disagreement.
- A: nothing rejected or queued. Q17 and Q18 were cut by the 20-question cap.
- B review queue (4): Q06 was the only `claim_verification` candidate (blind answer covered YYY; queued for a verdict-label mismatch on a two-part yes/no question). Q10 (`conceptual`, "what is gained by ...") was queued because the right quote sat under the wrong evidence id. Q14 (`synthesis`, "stylistic appeal, evidence, or both?") was queued because its qualification states an absence ("does not settle") that no sentence states. Q08 is a fair catch ("general public" vs "platform readers").
- Result: B releases 0 claim-verification and 1 synthesis question. Three of the four queued items are interpretive questions lost to evidence bookkeeping on qualifications, not to bad questions.
- v3: 4 of 23 dropped; two of the three `synthesis` candidates (Q19, Q23) went, both for "presupposes ...". Of the 19 left, 16 are single-paper and the 3 two-paper ones are all citation-fidelity.
- So the new prompt and review make questions cleaner by removing the ones that need reasoning across papers.

**P2-5. One kind of uncertainty only.** Every result in A is hedged with the same caveat, every `unjustified_conclusion` is an overclaim, and verdicts are 4 `supported`, 1 `insufficient_support`, never `contradicted`. A system that hedges everything is never wrong. There is no question whose correct answer is a confident "yes, shown" or "no, refuted".

**P2-6. Repetitive question patterns.**
- A: 15 of 20 questions contain "taxonom... of ambiguous search intent(s)"; 6 contain the exact phrase "a proposed taxonomy of ambiguous search intents"; 11 of 20 are two-part; mean length 35 words (B: 26).
- Both: three citation-fidelity questions with the fixed frame "Does <title> describe/report <title> fairly ...".
- A's questions take one knowledge item each, roughly in list order (Q01→K05, Q02→K03, Q03→K04, Q04→K08, Q05→K06, Q06→K09, Q07→K10, ...). v3 does the same (Q01→K03 ... Q22→K27).

**P2-7. Paper-level science and naturalness (Collection A).** See 1.1: taxonomy with no named categories; empirical paper with no sample size; the non-existent comparison at paper_b:L67; "common form of overlap" without measurement; status tags in prose; no references. These were approved by a human reader, so the check used for approval does not look at whether the evidence could support the claim.

**P2-8. Metadata contradicts the pipeline's own checks.** A-Q16 `min_papers: 2` with `needed_to_answer: no`; A-Q22 `synthesis` with `min_papers: 1`; A-Q15 and Q19 `min_papers: 2` with `inconclusive`. Any metric grouped by `min_papers` will overstate multi-paper questions.

**P2-9. The 20-question cap keeps flagged questions and drops clean ones.** B drops Q21, Q25, Q26 (no flags; Q26 is a two-paper question with blind coverage YYYY) and keeps Q15 and Q16 (blind coverage "pp"). `benchmark.select` only looks at `guessable`, category and paper spread (`benchmark.py:389-411`).

#### P3

- **P3-1. Numerical-extraction bias is small.** A: 1 of 20 questions needs a number (Q10). B: about 7 of 20 need a figure, one is a pure lookup (Q19), none needs a calculation. The opposite risk is larger in A: definition look-ups (Q01-Q05).
- **P3-2.** B-Q02 and B-Q05 choose which table rows are "required" without a rule.
- **P3-3.** v3: Q15 and Q22 have the same two propositions; rewrites such as "a chosen comparison taxonomy" (Q07) are clumsy.
- **P3-4.** A: table header "| Subject | shared ambiguous query set |"; 0.71 printed as 0.710; future publication years.

### 2.3 Audit checklist

| Dimension | Collection A | Collection B | Findings |
|---|---|---|---|
| Required propositions minimal and necessary | No | No | P1-1 |
| Essential qualifications truly essential | No (same two caveats in 4 questions) | No (every question has one) | P1-1 |
| Evidence entails the item | Mostly yes at paragraph level; fragments at sentence level | Mostly yes; some from abstracts and anachronistic text | P1-8, P1-6 |
| AND / OR sets | AND = adjacent sentences; OR nearly absent | same | P1-2, P1-8 |
| Answerability from the papers | Yes | Yes, except items resting on unsupported claims | P1-4 |
| Genuine cross-paper dependence | About 0 of 20 outside citation-fidelity | About 2 of 20 | P1-2 |
| Citation fidelity | No negative class; real drifts unasked | Useful split verdicts, but circular evidence in Q28 | P1-5, P1-6 |
| Scientific uncertainty | One uniform hedge | More varied | P2-5 |
| Unsupported interpretations in gold | Few (B's inference stated as finding) | "checkable events", "effect larger than mention rate" | P1-4, P1-5 |
| Repetitive patterns | Strong | Mild | P2-6 |
| Numerical-extraction bias | None | Small | P3-1 |
| Gold penalises valid concise answers | Yes | Yes | P1-1, P2-1 |
| Question depends on invalid paper claim | Q08, Q15, Q16 | Q01, Q03, Q07, Q09, Q12, Q24, Q27 | P1-4 |
| Rejection of challenging reasoning | Nothing rejected | Weak signal in queue; clear in v3 drops | P2-4 |
| Answer leakage in wording | High (28% closed-book) | Lower (13%) | P1-3 |

### 2.4 Verdict: natural information-seeking or document comprehension?

My classification of every released question (I = a researcher could ask it before reading; C = only makes sense after reading the paper; T = citation-fidelity template):

| | I | C | T |
|---|---|---|---|
| Collection A, run4 (20) | 2-3: Q07, Q20, borderline Q13 | 14-15 | 3 |
| Collection B, baseline (20) | 15-16 | 1-2: Q19, borderline Q09 | 3 |
| v3 candidates (23) | 8-9: Q04, Q05, Q07, Q08, Q09, Q14, Q20, Q22, Q23 | 11-12 | 3 |

- **Collection A is document comprehension.** The questions name the paper's own coined terms ("category boundary", "finer category", "mixed readings"), restate its rules and ask for the reasoning in the paragraph. The two natural ones (Q07, Q20) are also the most guessable.
- **Collection B reads as real information seeking.** Questions like Q04, Q11, Q12, Q17, Q22 are what someone surveying the topic would type. But the papers under them are less trustworthy (P1-4, P1-6).
- **v3 moves A's style about a third of the way.** The boilerplate phrase is gone, 8-9 of 23 are natural. It still asks one question per knowledge item in list order, still leaks in Q10, Q16, Q18, and its review step removes the open synthesis questions (P2-4).
- **Genuine evidence requirement.** In A a question usually needs one paragraph of one paper; gold evidence is two or three adjacent sentences. In B about half need two separated passages, and two need more than one paper.
- Caveat on this comparison: P0-1. A and B differ in question path, idea and curation, so this is not evidence that paper-first generation is better.

### 2.5 What I did not do

- No model calls, no scorer run. Statements about score impact assume essential qualifications count toward the score; I did not read the scorer.
- I answered 14 of 20 questions per collection blind, not all 20. After step 2 the only change to Part 1 was the count in the two table headings (13 → 14); the blind answers themselves were not touched.
- I read the decision code only far enough to explain flags, selection and the ledger pruning.
- Disagreement with Haiku's gold was not treated as proof the gold is wrong: every case above cites the paper passage that supports the alternative.

### 2.6 Smallest fixes, in order

1. Re-export both runs with the current ledger code and re-run the audit (P1-7).
2. Make the earliest paper unable to see later links in the baseline writer (P1-6).
3. Cap gold at the propositions the question asks for; move caveats to optional unless the question asks about limits; add an "acceptable alternatives" field (P1-1, P2-1).
4. Let flags gate: closed-book coverage of half or more, `single_paper_sufficient`, `synthesis_single_paper` (P1-3, P1-2, P1-9).
5. In the study, do not allow `Result / established` on a design that cannot observe it, and check `fidelity` of attributed claims against the modal wording of the source (P1-4, P1-5). Plant at least one unfaithful attribution so citation fidelity has a negative class.
6. Add all restatements as OR-alternatives by code, using paragraph-level passages (P1-8).
