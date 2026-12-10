# Curated fixture B: run2 (baseline) vs run3

MANUALLY CURATED INTEGRATION-TEST OUTPUT. Papers were human-approved (see input/README.md); this is not an automatically generated collection.

Statuses: kept / rejected / needs_review (needs_review = unresolved after the one gold repair; private review queue, never released). Evidence notation: `(a AND b) OR (c)`: inner set = passages needed together, alternatives = each sufficient alone.

| Q | category | run2 | run3 | cause of run2 rejection (my diagnosis) | cross-paper (run3) |
|---|---|---|---|---|---|
| Q01 | conceptual | kept | kept | - | relevant in PaperA; needed to answer: no; needed to verify: False |
| Q02 | conceptual | kept | kept | - | relevant in PaperA; needed to answer: no; needed to verify: False |
| Q03 | explanation | kept | kept | - | relevant in PaperA; needed to answer: no; needed to verify: False |
| Q04 | explanation | kept | kept | - | relevant in PaperA; needed to answer: no; needed to verify: False |
| Q05 | methodology | kept | kept | - | relevant in PaperA; needed to answer: no; needed to verify: False |
| Q06 | scope_limitations | rejected (gold_unsupported) | kept | incorrect gold | relevant in PaperA; needed to answer: no; needed to verify: False |
| Q07 | contradiction_uncertainty | kept | kept (not in the 20 released: selection cap) | - | relevant in PaperA; needed to answer: no; needed to verify: False |
| Q08 | methodology | kept | kept | - | relevant in PaperB; needed to answer: no; needed to verify: False |
| Q09 | explanation | kept | kept | - | relevant in PaperB; needed to answer: no; needed to verify: False |
| Q10 | claim_verification | kept | kept | - | relevant in PaperB; needed to answer: no; needed to verify: False |
| Q11 | citation_fidelity | kept | kept | - | relevant in PaperA,PaperB; needed to answer: not_applicable; needed to verify: True |
| Q12 | citation_fidelity | kept | kept | - | relevant in PaperA,PaperB; needed to answer: not_applicable; needed to verify: True |
| Q13 | synthesis | rejected (gold_unsupported) | kept | incomplete evidence annotation | relevant in PaperA,PaperB; needed to answer: inconclusive; needed to verify: False |
| Q14 | contradiction_uncertainty | rejected (blind_disagrees) | kept | too-strict / over-demanding gold | relevant in PaperB,PaperC; needed to answer: no; needed to verify: False |
| Q15 | synthesis | rejected (gold_unsupported) | kept | incomplete evidence annotation | relevant in PaperB,PaperC; needed to answer: yes; needed to verify: False |
| Q16 | explanation | kept | kept | - | relevant in PaperA,PaperC; needed to answer: inconclusive; needed to verify: False |
| Q17 | scope_limitations | rejected (gold_unsupported) | kept | incomplete evidence annotation | relevant in PaperC; needed to answer: no; needed to verify: False |
| Q18 | explanation | kept | kept (not in the 20 released: selection cap) | - | relevant in PaperC; needed to answer: no; needed to verify: False |
| Q19 | synthesis | kept | kept | - | relevant in PaperB,PaperC; needed to answer: inconclusive; needed to verify: False |
| Q20 | claim_verification | kept | kept | - | relevant in PaperC; needed to answer: no; needed to verify: False |
| Q21 | citation_fidelity | rejected (gold_unsupported) | kept | wrong evidence-set construction | relevant in PaperB,PaperC; needed to answer: not_applicable; needed to verify: True |
| Q22 | synthesis | rejected (gold_unsupported) | kept | incorrect gold | relevant in PaperC; needed to answer: no; needed to verify: False |

## Summary

- run2: 15 kept, 7 rejected. run3: 22 kept, 0 rejected, 0 needs_review; 20 released (selection cap of 20 on non-guessable, category spread).
- Cause of the 7 run2 rejections (my diagnosis, one primary cause each): incorrect gold 2; incomplete evidence annotation 3; too-strict / over-demanding gold 1; wrong evidence-set construction 1. Verifier mistakes: 0 (every judge finding was justified by what the gold cited). Invalid question: 0 (but all 7 had a vague source referent in their wording, rewritten in run3).
- Questions rewritten for standalone wording: 22 of 22 (Q01, Q02, Q03, Q04, Q05, Q06, Q07, Q08, Q09, Q10, Q11, Q12, Q13, Q14, Q15, Q16, Q17, Q18, Q19, Q20, Q21, Q22); a title-quoted citation question keeps the titles. Rewrites are Haiku's, validated by a regex for document referents and the question_review; some still carry the presupposition of the original (for example Q06, Q07, Q14).
- Near paraphrases dropped by the new rule (same category and at least 2/3 of the later question's required propositions restated): none. Shared evidence with different reasoning stays (for example the comparison study's finding feeds Q09, Q13, Q15, Q19, Q22). The old token-overlap duplicate test wrongly dropped Q12 as a duplicate of Q11 in an intermediate run because both name the same two titles; quoted titles no longer count.
- The category list is a menu the question writer chooses from. It was not validated against any data (no inter-rater check, categories overlap, e.g. explanation / methodology / conceptual). No distribution is forced; selection only prefers variety.

## Per question

### Q01 [conceptual] run2 kept -> run3 kept

Original wording: What does the taxonomy paper mean by a category boundary, and why does it insist that queries be classified by the relation among their readings rather than by surface wording or topic?
Rewritten wording: What is a category boundary in a proposed taxonomy of ambiguous search intents, and why are queries classified by the relation among their readings rather than by surface wording or topic?
Review issues: refers to an unidentified paper; 'the taxonomy paper' is not identified

run3 flags: ['blind_incomplete']; repair: A reader who had all the papers answered the question differently from this gold. Their answer: In the proposed taxonomy, a category boundary is a rule that decides whether a query falls under one category or another by testing the query's 

Required propositions (run3):
- AP1: A category boundary is a rule that decides whether a query falls under one category or another by testing the query's readings. -- evidence: (PaperA:P045 AND PaperA:P046)
- AP2: Queries are classified by the relation among their readings, not by surface form, length or the topic they mention, so identical wording can fall into different categories when the readings differ. -- evidence: (PaperA:P048 AND PaperA:P049 AND PaperA:P050)
- AP3: A category defined only by example is hard to apply, whereas a category defined by a boundary rule can be applied to a new query by carrying out the test the rule specifies. -- evidence: (PaperA:P052 AND PaperA:P053)
Essential qualifications (run3, each with evidence):
- The test may be a judgement and may be uncertain at the margins. -- evidence: (PaperA:P054)
Optional context (run3, never scored):
- none
Run2 evidence sets for comparison: AP1: (PaperA:P046); AP2: (PaperA:P048 AND PaperA:P049); AP3: (PaperA:P050); AP4: (PaperA:P052 AND PaperA:P053)

Cross-paper dependence: relevant text in ['PaperA']; several papers needed to answer: **no**; several needed to verify: False.

### Q02 [conceptual] run2 kept -> run3 kept

Original wording: How does the taxonomy paper separate interpretive ambiguity from granularity ambiguity, and what single question does it suggest a classifier ask to tell them apart?
Rewritten wording: How does a proposed taxonomy of ambiguous search intents separate interpretive ambiguity from granularity ambiguity, and what single question does it suggest a classifier ask to tell them apart?
Review issues: refers to an unidentified paper; 'the taxonomy paper' is not identified

run3 flags: none

Required propositions (run3):
- AP1: Interpretive ambiguity is where the competing readings address different needs. -- evidence: (PaperA:P057 AND PaperA:P058)
- AP2: Granularity ambiguity is where the competing readings address the same need at different levels of detail. -- evidence: (PaperA:P060 AND PaperA:P061)
- AP3: The single question is whether the readings are about one need, which makes the query a candidate for granularity ambiguity, or about different needs, which makes it a candidate for interpretive ambiguity. -- evidence: (PaperA:P066 AND PaperA:P067 AND PaperA:P068)
Essential qualifications (run3, each with evidence):
- The distinction is not always sharp, and not every query falls cleanly on one side. -- evidence: (PaperA:P065)
Optional context (run3, never scored):
- The question is answerable in many cases and gives the boundary a definite point of application. -- evidence: (PaperA:P069)
Run2 evidence sets for comparison: AP1: (PaperA:P058); AP2: (PaperA:P061); AP3: (PaperA:P067 AND PaperA:P068)

Cross-paper dependence: relevant text in ['PaperA']; several papers needed to answer: **no**; several needed to verify: False.

### Q03 [explanation] run2 kept -> run3 kept

Original wording: Why does the taxonomy paper count a query as ambiguous only when its readings are both plausible and would lead to different results, and what would be lost if the divergence condition were dropped?
Rewritten wording: Why does a proposed taxonomy of ambiguous search intents count a query as ambiguous only when its readings are both plausible and would lead to different results, and which queries does this exclude?
Review issues: refers to an unidentified paper; 'the taxonomy paper' is not identified; asks a counterfactual the paper does not address

run3 flags: none

Required propositions (run3):
- AP1: A reading must be plausible, meaning a reasonable searcher could intend it, so a reading that is merely possible in an abstract sense does not count. -- evidence: (PaperA:P037)
- AP2: The readings must diverge, so that choosing one rather than another changes what the searcher would be shown. -- evidence: (PaperA:P038)
- AP3: A query whose plausible readings would retrieve the same pages is ambiguous only in a weak sense, and the taxonomy does not attempt to sort such cases. -- evidence: (PaperA:P039)
- AP4: The definition is kept deliberately narrow so that the categories have a clear object. -- evidence: (PaperA:P040)
Essential qualifications (run3, each with evidence):
- none
Optional context (run3, never scored):
- none
Run2 evidence sets for comparison: AP1: (PaperA:P035); AP2: (PaperA:P037); AP3: (PaperA:P038 AND PaperA:P039); AP4: (PaperA:P040)

Cross-paper dependence: relevant text in ['PaperA']; several papers needed to answer: **no**; several needed to verify: False.

### Q04 [explanation] run2 kept -> run3 kept

Original wording: What reasoning does the taxonomy paper give for assigning a query with nested readings to the finer category, while allowing a query with independent readings to sit in several categories?
Rewritten wording: What reasoning supports assigning a query with nested readings to the finer category, while allowing a query with independent readings to sit in several categories, in a proposed taxonomy of ambiguous search intents?
Review issues: refers to an unidentified paper; 'the taxonomy paper' is not identified

run3 flags: ['blind_partial_coverage']

Required propositions (run3):
- AP1: A query with independent readings may belong to more than one category, because each reading places it in a different category and neither placement is wrong, and forcing a single category would hide a real ambiguity. -- evidence: (PaperA:P095 AND PaperA:P101)
- AP2: A query with nested readings is assigned to the finer category, because the finer category captures the more specific structure and the coarser category would discard information. -- evidence: (PaperA:P098 AND PaperA:P099)
- AP3: The asymmetry is deliberate, since allowing membership in both coarse and fine categories for nested readings would double-count the query and obscure that one reading subsumes the other. -- evidence: (PaperA:P100 AND PaperA:P102)
Essential qualifications (run3, each with evidence):
- The rule can only be as good as the test for nesting, which requires judgement when the readings are close. -- evidence: (PaperA:P104)
Optional context (run3, never scored):
- none
Run2 evidence sets for comparison: AP1: (PaperA:P095); AP2: (PaperA:P101); AP3: (PaperA:P098 AND PaperA:P099); AP4: (PaperA:P102)

Cross-paper dependence: relevant text in ['PaperA']; several papers needed to answer: **no**; several needed to verify: False.

### Q05 [methodology] run2 kept -> run3 kept

Original wording: How does the taxonomy paper's conceptual analysis proceed from distinctions to categories, and what kind of claim does this method support and not support?
Rewritten wording: How does conceptual analysis proceed from explicit conceptual distinctions to categories and boundary rules in a proposed taxonomy of ambiguous search intents, and what kind of claim does this method support and not support?
Review issues: refers to an unidentified paper; 'the taxonomy paper' is not identified

run3 flags: ['blind_partial_coverage']

Required propositions (run3):
- AP1: Categories are derived by argument from explicit conceptual distinctions, not drawn from a corpus of queries or tuned against user judgements. -- evidence: (PaperA:P074 AND PaperA:P075)
- AP2: For each pair of adjacent categories the boundary rules are checked for coherence, and a boundary that fails the check is revised rather than given an exception. -- evidence: (PaperA:P080 AND PaperA:P081)
- AP3: The method supports only claims of conceptual clarity and coherence. -- evidence: (PaperA:P086)
- AP4: The method does not establish that the categories correspond to searcher behaviour, that they are the categories a practitioner would need, or that they are the most useful partition. -- evidence: (PaperA:P084)
Essential qualifications (run3, each with evidence):
- none
Optional context (run3, never scored):
- none
Run2 evidence sets for comparison: AP1: (PaperA:P073 AND PaperA:P075 AND PaperA:P078 AND PaperA:P079 AND PaperA:P080 AND PaperA:P081); AP2: (PaperA:P083 AND PaperA:P084 AND PaperA:P086)

Cross-paper dependence: relevant text in ['PaperA']; several papers needed to answer: **no**; several needed to verify: False.

### Q06 [scope_limitations] run2 rejected -> run3 kept

Original wording: Which kinds of queries and which settings does the taxonomy paper expressly leave outside its boundary and overlap rules?
Rewritten wording: Which kinds of queries and which settings does a proposed taxonomy of ambiguous search intents expressly leave outside its boundary and overlap rules?
Review issues: refers to an unidentified paper; 'the taxonomy paper' is not identified

Run2 rejection: gold_unsupported: The reference answer's claim that sessions of queries are excluded (because the definition applies to single queries) appears in no passage, and the qualifications omit the passages' caveats that the overlap rule's practical validity remains open and that the paper makes no claims 
Diagnosis: **incorrect gold**. The reference answer asserted that sessions of queries are excluded; no cited passage says so (uncited assertion). The paper does say it elsewhere, so the fix was evidence, not removal.

run3 flags: ['gold_repaired', 'qualifications_incomplete', 'blind_incomplete']; repair: A reader who had all the papers answered the question differently from this gold. Their answer: The taxonomy's boundary and overlap rules are expressly limited to text queries in general web search. It excludes specialised settings such as 

Required propositions (run3):
- AP1: The boundary and overlap rules are stated for text queries only, and they are not extended to image, voice or mixed-modality queries. -- evidence: (PaperA:P110 AND PaperA:P111)
- AP2: The taxonomy is restricted to general web search, and specialised settings such as legal retrieval and enterprise search are not addressed. -- evidence: (PaperA:P031 AND PaperA:P033)
- AP3: The boundary and overlap rules have not been checked against organisational practice. -- evidence: (PaperA:P112)
- AP4: A sequence of queries in a session is not treated as one intent. -- evidence: (PaperA:P042)
Essential qualifications (run3, each with evidence):
- none
Optional context (run3, never scored):
- none
Run2 evidence sets for comparison: AP1: (PaperA:P009 AND PaperA:P110 AND PaperA:P111); AP2: (PaperA:P112 AND PaperA:P113 AND PaperA:P033)

Cross-paper dependence: relevant text in ['PaperA']; several papers needed to answer: **no**; several needed to verify: False.

### Q07 [contradiction_uncertainty] run2 kept -> run3 kept

Original wording: Has the taxonomy paper's overlap rule been shown to work on actual queries, or is that question still unresolved in its own account?
Rewritten wording: Has an overlap rule for ambiguous search queries, one that places queries with independent readings in several categories and queries with nested readings in the finer category, been shown to work on actual queries, or is that still unresolved?
Review issues: "the taxonomy paper's" overlap rule is not identified; "in its own account" points to a specific document

run3 flags: ['blind_partial_coverage', 'guessable']

Required propositions (run3):
- AP1: The taxonomy paper states that whether the overlap rule holds in practice has not been settled. -- evidence: (PaperA:P117)
- AP2: The rule would have to be examined against collections of queries and against queries annotated by people who judge their readings before its practical fit could be assessed. -- evidence: (PaperA:P119)
Essential qualifications (run3, each with evidence):
- The rule's support is conceptual: argument shows it is coherent, and coherence is not the same as correspondence with how queries are actually read. -- evidence: (PaperA:P118)
Optional context (run3, never scored):
- The comparison study reports that it cannot say whether the overlap rule performs well on the queries where it matters most. -- evidence: (PaperB:P136)
- A later case study in one organisational setting reports that the overlap rule does not hold for queries whose readings are partly nested and partly independent. -- evidence: (PaperC:P005)
Run2 evidence sets for comparison: AP1: (PaperA:P117 AND PaperA:P118 AND PaperA:P119 AND PaperA:P122)

Cross-paper dependence: relevant text in ['PaperA']; several papers needed to answer: **no**; several needed to verify: False.

### Q08 [methodology] run2 kept -> run3 kept

Original wording: Why did the comparison study apply the reference taxonomy and the alternatives to one shared query set with one annotator group, and what does this design allow it to separate?
Rewritten wording: Why would a comparison of a reference taxonomy of ambiguous search intents and two alternative taxonomies apply all of them to one shared query set with one annotator group, and what does that design allow the comparison to separate?
Review issues: "the comparison study" is not identified; "the reference taxonomy" is not identified

run3 flags: ['gold_repaired', 'blind_quotes_not_found']; repair: A check against the cited passages found: The optional_context item combines two claims (queries chosen to admit several readings, and no representativeness claim), but its evidence sets list E052 and E053 as alternatives, so neither passag

Required propositions (run3):
- AP1: Applying all three taxonomies to one shared query set means differences in placement cannot be attributed to differences in the queries. -- evidence: (PaperB:P064 AND PaperB:P066)
- AP2: Using one annotator group for every query and every scheme means differences between schemes are not confounded with differences between annotators. -- evidence: (PaperB:P071)
- AP3: The same procedure applied to every query and every scheme allows the placements to be compared query by query. -- evidence: (PaperB:P063)
Essential qualifications (run3, each with evidence):
- Because one annotator group classified every query under every scheme, the design cannot separate the effect of the scheme from the effect of the people applying it. -- evidence: (PaperB:P160)
- The agreement rate measures concordance with the reference taxonomy, not with a neutral standard, so it does not establish which scheme is right. -- evidence: (PaperB:P077)
Optional context (run3, never scored):
- The query set was chosen to contain queries that admit several readings, and it is not claimed to represent search traffic in general. -- evidence: (PaperB:P068 AND PaperB:P165)
Run2 evidence sets for comparison: AP1: (PaperB:P064 AND PaperB:P065 AND PaperB:P066); AP2: (PaperB:P061 AND PaperB:P062 AND PaperB:P070 AND PaperB:P071)

Cross-paper dependence: relevant text in ['PaperB']; several papers needed to answer: **no**; several needed to verify: False.

### Q09 [explanation] run2 kept -> run3 kept

Original wording: How does the comparison study's finding that disagreements cluster on multi-reading queries bear on where the taxonomies' rules are weakest?
Rewritten wording: How does a finding that disagreements between competing taxonomies of ambiguous search intent cluster on queries with several plausible readings bear on where those taxonomies' rules are weakest?
Review issues: "the comparison study" and "the taxonomies" are not identified

run3 flags: ['qualifications_incomplete', 'blind_partial_coverage']

Required propositions (run3):
- AP1: Disagreements between the taxonomies concentrate on queries whose readings fit more than one category, while queries with a single clear reading tended to be placed alike. -- evidence: (PaperB:P098 AND PaperB:P100)
- AP2: The study infers that most disagreements come from category boundaries rather than from the choice of categories, which directs attention to the boundary rules and the overlap rule. -- evidence: (PaperB:P105 AND PaperB:P132)
Essential qualifications (run3, each with evidence):
- The boundary inference goes beyond the evidence, because the study did not vary categories and boundaries independently. -- evidence: (PaperB:P106)
- The concentration of disagreements is partly a product of the query set, which contains many multi-category queries by construction. -- evidence: (PaperB:P167)
Optional context (run3, never scored):
- The observation does not say which scheme handled the multi-category queries correctly. -- evidence: (PaperB:P101)
Run2 evidence sets for comparison: AP1: (PaperB:P098) OR (PaperB:P100); AP2: (PaperB:P105); AP3: (PaperB:P132 AND PaperB:P134)

Cross-paper dependence: relevant text in ['PaperB']; several papers needed to answer: **no**; several needed to verify: False.

### Q10 [claim_verification] run2 kept -> run3 kept

Original wording: Does the comparison study support the claim that alternative taxonomy 1 usually agrees with the reference taxonomy, and how far does its own caveat limit that claim?
Rewritten wording: In a comparison of a reference taxonomy of ambiguous search intents against two alternative taxonomies, do the results support the claim that the first alternative usually agrees with the reference, and how far does the caveat attached to those results limit that claim?
Review issues: "the comparison study" and "the reference taxonomy" are not identified

run3 flags: none

Required propositions (run3):
- AP1: Alternative taxonomy 1 placed queries in the same category as the reference taxonomy for most queries but not all, with an agreement rate of 0.710 on the shared query set. -- evidence: (PaperB:P082 AND PaperB:P083)
Essential qualifications (run3, each with evidence):
- The comparison uses one annotator group and a limited query set, so the agreement rates are not general. -- evidence: (PaperB:P155)
- The agreement result is established for the shared query set and for the one annotator group that performed the classifications. -- evidence: (PaperB:P084)
Optional context (run3, never scored):
- Alternative taxonomy 2 has a lower agreement rate of 0.480 with the reference taxonomy. -- evidence: (PaperB:P091)
Run2 evidence sets for comparison: AP1: (PaperB:P082 AND PaperB:P083); AP2: (PaperB:P158) OR (PaperB:P155); AP3: (PaperB:P077)

Cross-paper dependence: relevant text in ['PaperB']; several papers needed to answer: **no**; several needed to verify: False.

### Q11 [citation_fidelity] run2 kept -> run3 kept

Original wording: Does the comparison study describe the taxonomy paper's overlap rule fairly, including the distinction it draws between independent and nested readings?
Rewritten wording: Does the comparison study titled "Competing Cuts: Comparing Alternative Taxonomies of Ambiguous Intent" describe the overlap rule of the taxonomy titled "Drawing the Lines: A Taxonomy of Ambiguous Search Intents" fairly, including its distinction between independent and nested readings?
Review issues: "the comparison study" and "the taxonomy paper" are not identified by title

run3 flags: none

Required propositions (run3):
- AP1: The comparison study describes the taxonomy's overlap rule as the taxonomy states it: independent readings may belong to more than one category, while nested readings are assigned to the finer category. -- evidence: (PaperB:P046 AND PaperB:P047 AND PaperA:P095 AND PaperA:P098)
Essential qualifications (run3, each with evidence):
- none
Optional context (run3, never scored):
- The taxonomy paper gives the reason for the finer category: it captures the more specific structure of the query, and the coarser assignment would discard information. -- evidence: (PaperA:P099)
Run2 evidence sets for comparison: AP1: (PaperB:P046 AND PaperA:P095); AP2: (PaperB:P047 AND PaperA:P098)

Cross-paper dependence: relevant text in ['PaperA', 'PaperB']; several papers needed to answer: **not_applicable**; several needed to verify: True.

### Q12 [citation_fidelity] run2 kept -> run3 kept

Original wording: Does the comparison study describe the taxonomy paper's proposal fairly in terms of how explicit its categories, boundaries and overlap rules are?
Rewritten wording: Does the comparison study titled "Competing Cuts: Comparing Alternative Taxonomies of Ambiguous Intent" describe the taxonomy titled "Drawing the Lines: A Taxonomy of Ambiguous Search Intents" fairly in terms of how explicit its categories, boundaries and overlap rules are?
Review issues: "the comparison study" and "the taxonomy paper" are not identified by title

run3 flags: none

Required propositions (run3):
- AP1: The comparison study describes the taxonomy as proposing a taxonomy whose categories, boundaries and overlap rules are defined explicitly, which matches the taxonomy paper's own statement. -- evidence: (PaperB:P056 AND PaperA:P003)
Essential qualifications (run3, each with evidence):
- The taxonomy is proposed, not validated, and its explicitness is a claim about its internal form rather than about how searchers behave. -- evidence: (PaperA:P136 AND PaperA:P083)
Optional context (run3, never scored):
- none
Run2 evidence sets for comparison: AP1: (PaperB:P056 AND PaperA:P003) OR (PaperB:P041 AND PaperA:P055); AP2: (PaperA:P136) OR (PaperA:P023)

Cross-paper dependence: relevant text in ['PaperA', 'PaperB']; several papers needed to answer: **not_applicable**; several needed to verify: True.

### Q13 [synthesis] run2 rejected -> run3 kept

Original wording: Given the taxonomy paper's stated limits, what does the comparison study add by applying the taxonomies to the same queries, and why does it matter for deciding whether a boundary or a category needs revising?
Rewritten wording: Applying several competing taxonomies of ambiguous search intent to the same ambiguous queries: what does this add beyond checking a single taxonomy's internal coherence, and why does it matter for deciding whether a category boundary or a category needs revising?
Review issues: 'the taxonomy paper' and 'the comparison study' are not identified by title; 'the taxonomy paper's stated limits' points to a specific document section

Run2 rejection: gold_unsupported: The reference answer and qualifications mention two alternative schemes, one annotator group, a limited query set, and agreement rates, none of which appear in the passages.
Diagnosis: **incomplete evidence annotation**. Qualifications named two alternative schemes, one annotator group and a limited query set with no evidence attached. Also labelled synthesis while every cited passage was from one paper (the taxonomy paper's limits were never cited).

run3 flags: ['blind_partial_coverage', 'cross_paper_inconclusive']

Required propositions (run3):
- AP1: The original taxonomy was supported only by argument for its internal coherence, and whether its overlap rule holds in practice was left open. -- evidence: (PaperA:P117 AND PaperA:P118)
- AP2: Applying the taxonomies to one shared set of ambiguous queries tests behaviour in practice rather than coherence, and shows that coherent schemes can still diverge. -- evidence: (PaperB:P130)
- AP3: Disagreements between the schemes concentrate on queries whose readings fit more than one category, and the study infers that most come from category boundaries rather than from the choice of categories. -- evidence: (PaperB:P098 AND PaperB:P105)
- AP4: If disagreement comes from boundaries, revising boundary rules, such as sharper decision rules or clearer overlap treatment, may reduce it without changing the categories, whereas if the categories were the source, boundary revision would not help much. -- evidence: (PaperB:P139 AND PaperB:P140)
Essential qualifications (run3, each with evidence):
- The boundary inference goes beyond the evidence, because categories and boundaries were not varied independently. -- evidence: (PaperB:P106) OR (PaperB:P169)
- The results come from one annotator group and a limited query set, so the agreement rates are not general. -- evidence: (PaperB:P155)
Optional context (run3, never scored):
- Agreement rates are measured against the reference taxonomy, not against a neutral standard. -- evidence: (PaperB:P077)
Run2 evidence sets for comparison: AP1: (PaperB:P129 AND PaperB:P130); AP2: (PaperB:P098); AP3: (PaperB:P105); AP4: (PaperB:P139 AND PaperB:P140)

Cross-paper dependence: relevant text in ['PaperA', 'PaperB']; several papers needed to answer: **inconclusive** (tested with PaperB alone: {'AP1': 'partly', 'AP2': 'partly', 'AP3': 'yes', 'AP4': 'yes'}); several needed to verify: False.

### Q14 [contradiction_uncertainty] run2 rejected -> run3 kept

Original wording: The comparison study reports that the reference taxonomy leaves more queries unplaced than an alternative. What reasons does the study give for this, and which of them does it leave unresolved?
Rewritten wording: A comparison of taxonomies of ambiguous search intent, applied to the same queries, found that one proposed taxonomy left a larger share of queries unplaced than an alternative. What reasons does the comparison offer for this, and which remain unresolved?
Review issues: 'the comparison study' and 'the reference taxonomy' are not identified; 'The comparison study reports' points to a specific document

Run2 rejection: blind_disagrees: the blind answer disagrees with the gold after a careful retry
Diagnosis: **too-strict / over-demanding gold**. AP1 (the unplaced shares 0.120 / 0.090) restates the question's own premise, so a correct answer need not repeat it. The blind answer was right: AP2-AP4 were covered. Not a verifier mistake. The cause is unresolved only in the sense the paper says: it leaves the cause open.

run3 flags: ['gold_repaired', 'qualifications_incomplete']; repair: These sentences of the reference answer are not stated by any required proposition, essential qualification or optional-context item, so they have no evidence: ["The comparison did not record the annotators' reasons in enough detail to choo

Required propositions (run3):
- AP1: One possible reason is that the proposed taxonomy's rules are narrower than the alternative's, so some queries fall outside every category. -- evidence: (PaperB:P147) OR (PaperC:P058)
- AP2: Another possible reason is that annotators found the proposed taxonomy's rules harder to apply to particular kinds of query. -- evidence: (PaperB:P148) OR (PaperC:P059)
- AP3: The comparison does not establish which reason is correct, and it treats the cause as an open matter. -- evidence: (PaperB:P149) OR (PaperB:P146)
Essential qualifications (run3, each with evidence):
- none
Optional context (run3, never scored):
- The reference taxonomy left 0.120 of the queries unplaced, compared with 0.090 for the alternative taxonomy 1. -- evidence: (PaperB:P109 AND PaperB:P114)
- A scheme that leaves more queries unplaced has fewer opportunities to agree, so the agreement and unplaced measures should be read together. -- evidence: (PaperB:P118)
- The study did not record the reasons annotators gave for leaving queries unplaced in enough detail to choose between the two possible reasons. -- evidence: (PaperB:P149)
Run2 evidence sets for comparison: AP1: (PaperB:P109 AND PaperB:P110); AP2: (PaperB:P147); AP3: (PaperB:P148); AP4: (PaperB:P149)

Cross-paper dependence: relevant text in ['PaperB', 'PaperC']; several papers needed to answer: **no**; several needed to verify: False.

### Q15 [synthesis] run2 rejected -> run3 kept

Original wording: Does the case study's finding about queries with partly nested and partly independent readings contradict the taxonomy paper's two-case treatment of overlap, and how does this relate to the comparison study's boundary finding?
Rewritten wording: Does a finding that the overlap rule of a taxonomy of ambiguous search intent fails for queries with partly nested and partly independent readings contradict that taxonomy's two-case treatment of overlap, and how does this relate to the finding that disagreements between taxonomies come mainly from category boundaries?
Review issues: 'the case study's finding' and 'the comparison study's boundary finding' are not identified; 'the taxonomy paper's two-case treatment' points to a specific document

Run2 rejection: gold_unsupported: The reference and qualifications cite a single organisational setting and a single annotator group, which no passage states, and the qualifications omit E049's caveat that the boundary inference goes beyond the evidence and is not a demonstrated decomposition.
Diagnosis: **incomplete evidence annotation**. Qualifications (one setting, one annotator group) cited no passage and a caveat of the comparison study was missing; AP2 and AP5 went beyond what the question asks (blind answer, correctly, omitted them).

run3 flags: ['qualifications_incomplete']

Required propositions (run3):
- AP1: The overlap rule does not hold for queries whose readings are partly nested and partly independent. -- evidence: (PaperC:P089)
- AP2: This contradicts the rule's two-case treatment of overlap, because the rule treats independent and nested readings as separate cases and the mixed case shows the two treatments do not cover every situation. -- evidence: (PaperC:P092)
- AP3: Disagreements between taxonomies concentrate on queries whose readings fit more than one category, and most come from category boundaries rather than from the choice of categories. -- evidence: (PaperB:P098 AND PaperB:P105)
- AP4: The failure finding is linked to this boundary finding, and it is inferred that the boundary rules need a third case for queries with mixed readings. -- evidence: (PaperC:P094 AND PaperC:P126)
Essential qualifications (run3, each with evidence):
- The mixed-case result is established only in one organisational setting, so it qualifies the result on mixed readings. -- evidence: (PaperC:P147)
- The comparison did not test whether the independent-versus-nested distinction is the right one, so it does not confirm the mixed-case failure. -- evidence: (PaperB:P134)
Optional context (run3, never scored):
- none
Run2 evidence sets for comparison: AP1: (PaperC:P089 AND PaperC:P092); AP2: (PaperC:P080 AND PaperC:P081); AP3: (PaperA:P092 AND PaperA:P093 AND PaperA:P096); AP4: (PaperB:P098 AND PaperB:P105); AP5: (PaperB:P134)

Cross-paper dependence: relevant text in ['PaperB', 'PaperC']; several papers needed to answer: **yes** (tested with PaperC alone: {'AP1': 'yes', 'AP2': 'yes', 'AP3': 'partly', 'AP4': 'yes'}); several needed to verify: False.

### Q16 [explanation] run2 kept -> run3 kept

Original wording: Why does the case study conclude that a third treatment is needed for mixed readings, and why can a two-case rule not represent such a query?
Rewritten wording: Why is a third treatment argued to be needed for queries with mixed readings, and why can an overlap rule with only two treatments not represent such a query?
Review issues: 'the case study' is not identified; 'a third treatment' refers to an unnamed document's inference

run3 flags: ['blind_partial_coverage', 'cross_paper_inconclusive']

Required propositions (run3):
- AP0: The reference rule places a query with independent readings in more than one category and a query with nested readings in the finer category. -- evidence: (PaperA:P095 AND PaperA:P098)
- AP1: A mixed query contains one pair of readings in which one is a more specific form of the other, and another pair of readings that are complete and separate. -- evidence: (PaperC:P084)
- AP2: The two-case rule gives no single answer for a mixed query, and either placement loses something the rule was built to keep: treating it as nested discards the independence of one reading, while treating it as independent ignores the nesting. -- evidence: (PaperC:P085 AND PaperC:P086 AND PaperC:P087)
- AP3: A rule that assigns every query to one of two treatments cannot represent a query that is both nested and independent, so a further treatment is inferred to be needed. -- evidence: (PaperC:P096) OR (PaperC:P094)
Essential qualifications (run3, each with evidence):
- The content of the third treatment has not been derived or tested; the need has been identified, but no rule has been constructed. -- evidence: (PaperC:P154)
- The inference that a third case is needed goes somewhat beyond the evidence, because candidate treatments were not tested. -- evidence: (PaperC:P098)
Optional context (run3, never scored):
- none
Run2 evidence sets for comparison: AP1: (PaperA:P092 AND PaperA:P093 AND PaperA:P096); AP2: (PaperC:P084 AND PaperC:P085); AP3: (PaperC:P086 AND PaperC:P087); AP4: (PaperC:P094 AND PaperC:P096)

Cross-paper dependence: relevant text in ['PaperA', 'PaperC']; several papers needed to answer: **inconclusive** (tested with PaperC alone: {'AP0': 'yes', 'AP1': 'partly', 'AP2': 'yes', 'AP3': 'yes'}); several needed to verify: False.

### Q17 [scope_limitations] run2 rejected -> run3 kept

Original wording: How far can the case study's failure of the overlap rule be generalised, given the setting it examined?
Rewritten wording: How far can an observed failure, in one organisational setting, of a classification rule for ambiguous queries with partly nested and partly independent readings be generalised to other collections?
Review issues: 'the case study's failure' is not identified; 'the examined setting' points to a specific study

Run2 rejection: gold_unsupported: The reference answer and the qualification call the setting 'organisational' and the other collections' 'recording practices', but the passages say only 'one setting' and 'other collections'.
Diagnosis: **incomplete evidence annotation**. The gold says 'organisational setting'; the cited passage says 'one setting'. The paper does say 'one organisational setting' in another passage that was not cited. The judge was right to ask for it.

run3 flags: ['blind_partial_coverage']

Required propositions (run3):
- AP1: The failure is established only for one organisational setting, and it has not been shown to be general. -- evidence: (PaperC:P149) OR (PaperC:P146)
- AP2: The failure is argued to follow from the structure of mixed queries rather than from the particular setting, a claim that is plausible on conceptual grounds but is not tested. -- evidence: (PaperC:P102 AND PaperC:P103)
Essential qualifications (run3, each with evidence):
- A result from one setting cannot show that the overlap rule fails everywhere. -- evidence: (PaperC:P101)
- The setting is not a test of whether the failure is general. -- evidence: (PaperC:P103)
Optional context (run3, never scored):
- none
Run2 evidence sets for comparison: AP1: (PaperC:P100); AP2: (PaperC:P089); AP3: (PaperC:P103)

Cross-paper dependence: relevant text in ['PaperC']; several papers needed to answer: **no**; several needed to verify: False.

### Q18 [explanation] run2 kept -> run3 kept

Original wording: How does the practice of giving each item a single intent label in the examined collections remove the overlap that the taxonomy's rules are meant to manage?
Rewritten wording: In an organisational setting studied as a qualitative case, how does giving each item a single intent label remove the overlap that a taxonomy of ambiguous search intent is meant to manage?
Review issues: 'the examined collections' is not identified; 'the examined collections' points to a specific study

run3 flags: ['blind_partial_coverage']

Required propositions (run3):
- AP1: Each item in the examined collections carries a single intent label, so an item that could fit more than one category receives one label and its other readings are not recorded. -- evidence: (PaperC:P105 AND PaperC:P106)
- AP2: The overlap rule assigns queries to one or more categories depending on whether their readings are independent or nested, and a single-label record has no room for a second category. -- evidence: (PaperC:P110 AND PaperC:P111)
- AP3: The rule may be well formed on paper, but the recording practice removes the information the rule needs. -- evidence: (PaperC:P112)
Essential qualifications (run3, each with evidence):
- The observation is established only within the one organisational setting examined, and only for items with genuinely overlapping readings. -- evidence: (PaperC:P118)
- The case study does not show that single labels are the only practice. -- evidence: (PaperC:P116)
Optional context (run3, never scored):
- none
Run2 evidence sets for comparison: AP1: (PaperC:P105 AND PaperC:P106); AP2: (PaperA:P095 AND PaperA:P098); AP3: (PaperC:P111)

Cross-paper dependence: relevant text in ['PaperC']; several papers needed to answer: **no**; several needed to verify: False.

### Q19 [synthesis] run2 kept -> run3 kept

Original wording: What design changes to search collections does the case study propose for recording overlapping intents, and how do they follow from the comparison study's finding about where disagreement comes from?
Rewritten wording: What design changes for recording overlapping search intents in collections would follow from the finding that disagreements between alternative taxonomies of ambiguous intent come from category boundaries rather than from the choice of categories?
Review issues: "the case study" and "the comparison study" are not identified by title

run3 flags: ['blind_partial_coverage', 'cross_paper_inconclusive']

Required propositions (run3):
- AP1: Because overlapping intents go unrecorded under single labels, the first proposed change is to let an item carry more than one intent label where its readings fit more than one category. -- evidence: (PaperC:P128 AND PaperC:P106)
- AP2: The second proposed change is that the record should also represent the reading structure of a query, indicating which readings are nested and which are independent. -- evidence: (PaperC:P131)
- AP3: The third proposed change is that the boundary rules should include a third treatment for mixed readings, and that indexes should be able to store that treatment. -- evidence: (PaperC:P133)
- AP4: The comparison study finds that disagreements concentrate on queries whose readings fit more than one category and infers that they come from category boundaries rather than from the choice of categories, and the case study uses this to argue that collections should represent boundary cases explicitly rather than force a single category onto them. -- evidence: (PaperB:P098 AND PaperB:P105 AND PaperC:P126)
Essential qualifications (run3, each with evidence):
- The design changes are proposals that have not been tested against a working system. -- evidence: (PaperC:P127)
- The boundary finding is an inference, not a demonstrated decomposition, because the comparison study used one annotator group and a limited query set and did not vary categories and boundaries independently. -- evidence: (PaperB:P106 AND PaperB:P155)
- The single-label observation comes from one organisational setting. -- evidence: (PaperC:P108)
- The third treatment for mixed readings was inferred but not derived or tested. -- evidence: (PaperC:P151)
Optional context (run3, never scored):
- The case study does not rely on its hypothesis about coarse categories for its core recommendations. -- evidence: (PaperC:P144)
Run2 evidence sets for comparison: AP1: (PaperC:P128); AP2: (PaperC:P131); AP3: (PaperC:P133); AP4: (PaperB:P174 AND PaperB:P178); AP5: (PaperC:P126)

Cross-paper dependence: relevant text in ['PaperB', 'PaperC']; several papers needed to answer: **inconclusive** (tested with PaperC alone: {'AP1': 'yes', 'AP2': 'yes', 'AP3': 'no', 'AP4': 'partly'}); several needed to verify: False.

### Q20 [claim_verification] run2 kept -> run3 kept

Original wording: Is the case study's hypothesis that coarse intent categories label collections more reliably than fine ones supported by evidence in the papers, and what would test it?
Rewritten wording: Is there evidence that coarse intent categories label collections more reliably than fine ones, and what would test that claim?
Review issues: "the case study's hypothesis" is not identified by title

run3 flags: ['blind_partial_coverage']

Required propositions (run3):
- AP1: The hypothesis that coarse categories label collections more reliably than fine ones was not tested, because no comparison of coarse and fine categories on labelling reliability was made. -- evidence: (PaperC:P138) OR (PaperC:P160)
- AP2: The hypothesis is consistent with the single-label observation and with the comparison study's boundary finding, and it is offered as a motivation rather than a basis for the design. -- evidence: (PaperC:P136 AND PaperC:P139)
- AP3: A test of the hypothesis would be a comparison of labelling reliability across category granularities, in several settings. -- evidence: (PaperC:P163)
Essential qualifications (run3, each with evidence):
- Whether splitting overlapping items across fine labels is the mechanism behind any difference in reliability is also untested. -- evidence: (PaperC:P161)
- The qualitative character of the study means it cannot decide these questions. -- evidence: (PaperC:P162)
Optional context (run3, never scored):
- The case study says the coarse-category hypothesis is the least supported claim in the paper. -- evidence: (PaperC:P159)
Run2 evidence sets for comparison: AP1: (PaperC:P009) OR (PaperC:P138); AP2: (PaperC:P139 AND PaperC:P159); AP3: (PaperC:P163); AP4: (PaperC:P161)

Cross-paper dependence: relevant text in ['PaperC']; several papers needed to answer: **no**; several needed to verify: False.

### Q21 [citation_fidelity] run2 rejected -> run3 kept

Original wording: Does the case study report the comparison study's finding about unplaced queries fairly, given what the comparison study says about its cause?
Rewritten wording: Does the paper "Overlap as Evidence: Interpretive Plurality and the Organisation of Information" report fairly the finding of "Competing Cuts: Comparing Alternative Taxonomies of Ambiguous Intent" that a reference taxonomy leaves some ambiguous queries unplaced, given what that comparison says about the cause?
Review issues: "the case study" is not identified by title; "the comparison study" is not identified by title

Run2 rejection: gold_unsupported: No passage quotes the case study, so the claims that it lists the two explanations and that its description is fair are unsupported.
Diagnosis: **wrong evidence-set construction**. The citing paper's passages and the cited paper's passages were given as ALTERNATIVE sets (OR) although both are required (AND). Every alternative on its own could not establish a fidelity verdict, so the judge correctly found it unsupported.

run3 flags: none

Required propositions (run3):
- AP1: The case study reports that the comparison study found a reference taxonomy leaves a share of ambiguous queries unplaced. -- evidence: (PaperC:P056 AND PaperB:P109)
- AP2: The case study gives the same two possible causes for the unplaced share that the comparison study gives: the reference rules may be narrower, so some queries fall outside every category, or annotators may have found them harder to apply to some kinds of query. -- evidence: (PaperC:P058 AND PaperC:P059 AND PaperB:P147 AND PaperB:P148)
Essential qualifications (run3, each with evidence):
- The comparison study does not establish the cause of the unplaced share and treats the cause as an open matter, and the case study says the same. -- evidence: (PaperC:P057 AND PaperB:P149)
Optional context (run3, never scored):
- The comparison study gives the reference taxonomy's unplaced share as 0.120, against 0.090 for alternative taxonomy 1. -- evidence: (PaperB:P109 AND PaperB:P110)
Run2 evidence sets for comparison: AP1: (PaperB:P109) OR (PaperC:P056); AP2: (PaperB:P146 AND PaperB:P149) OR (PaperC:P057); AP3: (PaperB:P147 AND PaperB:P148) OR (PaperC:P058 AND PaperC:P059)

Cross-paper dependence: relevant text in ['PaperB', 'PaperC']; several papers needed to answer: **not_applicable**; several needed to verify: True.

### Q22 [synthesis] run2 rejected -> run3 kept

Original wording: The case study's motivation says overlapping intents are lost in recording. How does this connect the comparison study's classification work to the question of what users can find in a search collection?
Rewritten wording: How could the recording of overlapping search intents in collections connect the finding that disagreement between alternative taxonomies of ambiguous intent comes from category boundaries to what users can find in a search collection?
Review issues: "the case study's motivation" is not identified; "the comparison study" is not identified by title

Run2 rejection: gold_unsupported: The reference answer says the comparison study's evidence concerns how annotators placed queries, but no passage mentions annotators; E110 only says the schemes were applied to a shared query set.
Diagnosis: **incorrect gold**. The reference answer ended with a claim about how 'annotators' placed queries that no cited passage states (uncited assertion).

run3 flags: ['qualifications_incomplete', 'blind_quotes_not_found', 'synthesis_single_paper']

Required propositions (run3):
- AP1: The case study takes the comparison study's finding that disagreements concentrate on queries whose readings fit more than one category, and come from category boundaries, and argues that, if that finding holds, boundary rules matter for the systems users search through. -- evidence: (PaperC:P029 AND PaperC:P023)
- AP2: The case study infers that how intents are recorded in collections shapes what users can find. -- evidence: (PaperC:P022)
- AP3: In the examined collections each item carries a single intent label, so the overlapping readings that the boundary rules distinguish are not recorded. -- evidence: (PaperC:P105 AND PaperC:P106)
Essential qualifications (run3, each with evidence):
- The link from recording to what users can find is the case study's own inference and holds only if that inference is right. -- evidence: (PaperC:P022 AND PaperC:P023)
- The single-label observation comes from one organisational setting, and its failures may not appear in other collections. -- evidence: (PaperC:P010)
- The boundary finding is an inference from one annotator group and a limited query set. -- evidence: (PaperB:P106 AND PaperB:P155)
- The comparison study's stated purpose is to see where category boundaries cause disagreement between classification schemes, not what users find. -- evidence: (PaperB:P030)
Optional context (run3, never scored):
- none
Run2 evidence sets for comparison: AP1: (PaperC:P022); AP2: (PaperC:P029) OR (PaperB:P098 AND PaperB:P105); AP3: (PaperC:P105 AND PaperC:P106)

Cross-paper dependence: relevant text in ['PaperC']; several papers needed to answer: **no**; several needed to verify: False.

## Calls and new tokens per stage

| stage | run2 calls | run2 new in | run2 new out | run3 calls (new / replayed) | run3 new in | run3 new out | run3 replayed in | run3 retry calls |
|---|---|---|---|---|---|---|---|---|
| blind | 24 | 529767 | 24073 | 26 / 0 | 528592 | 23940 | 0 | 0 |
| closed_book | 5 | 22303 | 4352 | 5 / 0 | 22789 | 4545 | 0 | 0 |
| compare | 39 | 190417 | 13404 | 48 / 3 | 235737 | 17755 | 14755 | 0 |
| gold | 6 | 152164 | 43730 | 5 / 0 | 140295 | 85626 | 0 | 1 |
| judge | 22 | 150112 | 18576 | 24 / 1 | 165198 | 23013 | 6204 | 0 |
| questions | 1 | 26328 | 1916 | 0 / 0 | 0 | 0 | 0 | 0 |
| repair_gold | 0 | 0 | 0 | 4 / 0 | 29089 | 4282 | 0 | 0 |
| TOTAL | 97 | 1071091 | 106051 | 112 / 4 | 1121700 | 159161 | 20959 | 1 |

