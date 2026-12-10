# Gold review sheet (kgval-v1)

Decisions: {'EXTEND_EVIDENCE': 126, 'AMBIGUOUS': 3, 'KEEP': 27, 'UNRESOLVED': 2, 'REVISE_GOLD': 23}. Evidence sets proposed: 113 (0 cross-group), dry run applied all. Dropped because only system citations found the passage: 13; dropped because they contain an existing gold set: 28.

## H01_Q03 AMBIGUOUS

**Question.** How were queries sampled and how many relevant documents did each query have in a comparison of retrieval scorers across topic-count subsets?

**Gold answer.** Queries were sampled at random within each subset, with 300 queries per subset. Each query had one relevant document.

**Validator.** The question names no study. Two other studies compare scorers across topic-count groups with different query counts (200/150/100; 250 each) and no stated random sampling. The gold covers only the Harbor study, so the wording fits two readings with different answers.

- Reading: The Harbor Passage Set comparison of a late-interaction and a single-vector scorer on single-topic and multi-topic query subsets: Queries were sampled at random within each subset, 300 per subset, split by topic labels of the relevant document. Each query had exactly one relevant document.
- Reading: The clinical guideline sections study comparing scorers across two-, three- and four-or-more-topic groups: Sections were grouped by agreed topic-label count and 200, 150 and 100 queries were sampled from the two-, three- and four-or-more-topic groups. Each query had one relevant document, the section it came from.

Decision (Aditya): 

## H01_Q13 UNRESOLVED

**Question.** How were clinical guideline sections grouped by topic count for a retrieval comparison, and how was the design arranged so that differences between scorers reflect scoring rather than training?

**Gold answer.** Sections were grouped by the number of topic labels that both annotators agreed on: two, three, or four or more. Both scorers ran on one shared pretrained passage encoder without retraining, so any difference between them comes from the scoring step rather than from training on clinical text.

**Validator.** validator output failed the checks twice

- Reading: Design of the Topic Count and Pooled Retrieval study (S4) on the Regional Clinic Guideline Set: Sections were grouped by the number of topic labels both annotators agreed on (two, three, four or more), with 200, 150 and 100 queries sampled. Both scorers share one pretrained encoder and neither is retrained, so differences come from scoring.

Decision (Aditya): 

## H01_Q15 REVISE_GOLD

**Question.** On clinical guideline sections with four or more topics, how does recall on minor-topic queries compare between late-interaction and single-vector retrieval?

**Gold answer.** On four-or-more-topic sections, late interaction reached 58.3 % minor-topic recall at 10 against 25.0 % for the single-vector scorer. Minor-topic queries are a measure this paper defines itself, as queries whose topic covers less than a third of the relevant section's tokens, and that definition was not tested against alternatives.

**Validator.** The gold's numbers (58.3 % vs 25.0 %) match the same study's table and are correctly stated. Other passages are other studies or overall recall. The gold omits the single-collection, partly documented annotation limit, so a qualification should be added.

- Revise `qualifications`: The gold omits that the minor-topic result comes from a single clinical guideline collection with partly documented topic annotation, a limit a correct answer should state (P06, P14).
  - Proposed: QL2: The 58.3 % versus 25.0 % minor-topic figures come from one clinical guideline collection (Regional Clinic Guideline Set) whose topic annotation is only partly documented, so the trend is not established on other collections.
- Reading: Topic Count and Pooled Retrieval on Clinical Guideline Sections (S3), minor-topic recall on four-or-more-topic sections: Late-interaction scorer reached 58.3% minor-topic recall versus 25.0% for the single-vector scorer, a 33.3-point gap.

Decision (Aditya): 

## H01_Q23 REVISE_GOLD

**Question.** How was the cap on vectors per document chosen for cluster-pooled late-interaction retrieval, and could that choice have affected the reported recall?

**Gold answer.** The cap of four vectors per document was fixed before the experiment and was not tuned on the test queries, so the reported recall is not optimised on the evaluation set. The cap still bounds how much token-level detail each document keeps.

**Validator.** Points AP1 and AP2 are correctly supported by G3 and G4, and no passage contradicts them. The gold omits a needed qualification: the recall applies only to the single cap of four, so other caps are untested.

- Revise `gold.qualifications (add QL2)`: The question asks whether the cap could have affected reported recall. The gold omits that the reported recall reflects only the single cap of four; other caps were not tested, so recall could differ under them.
  - Proposed: QL2: The reported recall is for one cap of four vectors per document, one encoder and one corpus; other caps were not tested, so recall under a different cap is not established. Evidence: P17 ("The result is limited to one cap, one encoder and one corpus"), with P15 as support.
- Reading: Cluster-pooled late-interaction study (S1), the cap of four vectors per document: The passages give no rationale for choosing the cap of four. They say the cap binds on documents with many clusters and controls retained token detail, and that results hold only for that one cap.

Decision (Aditya): 

## H01_Q25 REVISE_GOLD

**Question.** How does cluster-pooled late-interaction retrieval compare with full per-token retrieval and single-vector retrieval in recall on multi-topic and single-topic collections?

**Gold answer.** On multi-topic briefings, cluster-pooled late interaction reached 62.7 % recall at 10, 3.3 points below full late interaction (66.0 %) and 15.2 points above the single-vector scorer (47.5 %). On single-topic briefings the three scorers were close, at 70.5 % (full), 70.1 % (pooled) and 69.8 % (single-vector).

**Validator.** The gold's numbers match the cited table and discussion, and the new passages confirm them. The pooled result depends on the four-vector cap and single encoder/corpus, which the gold omits, so it needs a qualification. No new evidence is added because REVISE_GOLD is used.

- Revise `qualifications`: The gold has no qualifications, but the pooled-scorer figures hold only for the design that keeps at most four vectors per document (P10), with one encoder and one labelled corpus (P18). The gold omits this limit.
  - Proposed: The pooled-scorer figures apply to the design that keeps at most four vectors per document, with one encoder and one labelled briefing corpus; reach to other caps, models or collections is not established.
- Reading: Cluster Pooling for Multi-Topic Late-Interaction Retrieval study: recall at 10 for the three scorers on single-topic and multi-topic briefing subsets: Single-topic: all three close (full 70.5, pooled 70.1, single-vector 69.8). Multi-topic: full 66.0, pooled 62.7 (-3.3), single-vector 47.5 (-18.5). Pooled keeps most of the advantage.

Decision (Aditya): 

## H02_Q05 REVISE_GOLD

**Question.** Does the assessor group that produced relevance labels change the overall ordering of retrieval systems relative to a consensus-label ranking, and does that effect depend on query form?

**Gold answer.** Yes. Rankings built from general assessors' labels agree less with the consensus ranking than rankings built from specialist labels, on both short and long queries (tau 0.91 and 0.84, against 0.96 and 0.93). The fall from short to long queries is larger for general labels (0.91 to 0.84) than for specialist labels (0.96 to 0.93). These values come from one collection with twelve systems.

**Validator.** The gold's values and ordering claims are confirmed by the same study (P01, P11, P15, P19, P20). The gold misses that consensus is an adopted assumption, so a qualification must be added. No new evidence is listed because the decision is REVISE_GOLD.

- Revise `gold.qualifications`: The gold omits that the consensus label is an adopted assumption, not an independently established truth, so the agreement and ranking gaps measure closeness to consensus only (P06).
  - Proposed: QL2: The consensus label is adopted as the reference standard because the collection has no external truth; the results measure closeness to the adjudicated label, not correctness.
- Reading: The Harbourline news collection assessor study (S1), comparing specialist and general assessor labels against consensus: Yes. General labels move rankings further from consensus (tau 0.91 short, 0.84 long) than specialist labels (0.96, 0.93). The gap is larger on long queries, so the effect depends on query form.

Decision (Aditya): 

## H02_Q06 REVISE_GOLD

**Question.** Why might two qualified assessors give different relevance labels to the same document, and what rival accounts have been offered for such differences?

**Gold answer.** The study attributes much of the disagreement between assessor groups to documents that cover the topic only in part. It reads this as differing judgments about what counts as on topic rather than careless judging, but presents the reading as an inference that it did not test directly. A rival account is that general assessors simply attend less closely to the pairs, so the gap would reflect care rather than reading; the study leaves this open.

**Validator.** The gold is correct on S1's partial-topic finding, its reading-versus-care interpretation, and the untested care rival, all restated by P02, P09 and P17. But the question is general, and the think-aloud study's criteria-based account (P15, P19, P20) is missing, so the gold needs revision.

- Revise `gold.points (new point AP4) and reference_answer`: The question is general and asks for rival accounts of why qualified assessors differ. The gold covers only the S1 partial-topic/reading account and its untested care rival. It omits the later think-aloud study's account that disagreement also reflects other criteria, such as source credibility and currency (P15, P19, P20).
  - Proposed: AP4: Disagreement can also reflect criteria beyond topical fit. In a think-aloud study on the same collection, source credibility and currency mismatch together made up about a quarter of coded disagreement reasons, so a topicality-only account does not cover all disagreement. Qualification: these counts come from one collection and from sessions where assessors spoke as they judged. Add P15, P19 and P20 as supporting passages for AP4, and state AP4 in the reference answer.
- Reading: Why qualified assessors' relevance labels differ, and the rival explanations offered for those differences: Disagreement stems from topicality and completeness mismatch, and from differing readings of partial-topic scope. Rivals: general assessors attend less closely (untested), or criteria beyond relevance differ.

Decision (Aditya): 

## H02_Q10 REVISE_GOLD

**Question.** How can binary and graded relevance practices be compared on the same pool of documents?

**Gold answer.** The same specialist assessors judge the same pool under each practice. Graded labels are collapsed to binary by counting relevant and highly relevant as relevant, and both practices are then scored against the same full-depth graded consensus reference.

**Validator.** The gold's method points are correct and restated by P02 and P18. It omits the limit that the graded reference may favour graded practice (P17), so it needs a qualification. No new evidence is added, so the decision is REVISE_GOLD.

- Revise `qualifications`: The gold has no qualifications, but the study says the graded consensus reference shares the graded scheme and may favour graded practice. A correct answer should state this limit on the reference point (AP3). P17 states it, and P02 and P18 confirm the design, so this is a gap in the gold, not a new point.
  - Proposed: Qualification Q1: The full-depth consensus reference is built from graded labels, so it shares the graded scheme and may favour graded practice; closer agreement with it is not proof of a better ordering of systems. The comparison covers one collection (two forum subsets) and one team of specialist assessors.
- Reading: Method used in the Lantern forum study (S2) to compare binary and graded practice on one pool: Use a paired design: the same specialist assessors judge the same pool under each practice, four weeks apart. Collapse graded labels to binary by counting relevant and highly relevant as relevant.

Decision (Aditya): 

## H02_Q13 REVISE_GOLD

**Question.** What mechanism could make graded relevance labels yield rankings closer to a graded reference, and what kind of example illustrates it?

**Gold answer.** The account offered is that graded labels keep partial usefulness from marginal documents that binary labels discard, so systems returning marginal material look better under graded practice. This is an inference from the documents examined, not a separately tested mechanism. The example is a forum answer that repeated the query terms but gave an incorrect procedure: graded assessors placed it at the marginal level while binary assessors rejected it.

**Validator.** The gold's mechanism and example match the Lantern study, which is inferred rather than tested. P17 adds a needed limit: the graded reference may favour graded practice. Other passages are other studies or irrelevant.

- Revise `gold.qualifications`: The gold omits that the reference was built from graded labels, so it may favour graded practice and part of the closer agreement may reflect the shared scheme rather than better ordering. The question asks about closeness to a graded reference, so this limit is needed.
  - Proposed: QL2: The reference was built from graded labels and shares the graded scheme, so it may favour graded practice; the closer agreement may partly reflect that shared scheme. Evidence: P17.
- Reading: The Lantern forum collection binary-versus-graded study: the mechanism it proposes and the example type it uses: Graded labels keep partial usefulness that binary labels discard, so systems returning marginal documents look better. The example is marginal documents that are partly on topic. This is an untested inference.

Decision (Aditya): 

## H02_Q14 REVISE_GOLD

**Question.** How far can rankings compared under a graded scheme be generalised when the reference was built with that same scheme?

**Gold answer.** The reference was built from graded labels, so it shares the graded scheme, which may favour graded practice; part of the closer agreement may therefore reflect the shared scheme. The findings come from one collection and one team of specialist assessors, and whether they hold on other collections, with other assessors, or with a reference without the graded scheme remains to be shown.

**Validator.** Both gold points are supported by the Lantern study passages (G1–G6, P12, P14–P16). The gold omits a needed qualification: the four-level scheme is not a general standard, so the results do not transfer to other graded schemes. Revise the qualifications.

- Revise `gold.qualifications`: The gold has no qualifications, but a correct answer must note that the study used one four-level graded scheme. P11 says this scheme is not offered as a general standard for graded judgments, so the findings do not carry over to other graded schemes.
  - Proposed: The findings apply to the four-level graded scheme used in this study (not relevant, marginal, relevant, highly relevant), which is not offered as a general standard for graded judgments; they do not establish the result for other graded schemes.
- Reading: The Lantern binary versus graded relevance practice study, which used a graded consensus reference: Only to the two Lantern forum subsets, from one collection and one assessor team. Graded reference may favour graded practice, so gains are relative to it.

Decision (Aditya): 

## H03_Q03 REVISE_GOLD

**Question.** What must be assumed about subject labels on forum posts for topic-matched evaluation to be valid, and where has the resulting change in accuracy been measured so far?

**Gold answer.** Topic-matched evaluation assumes that the thread subject labels describe each post's subject accurately. The loss under topic matching has been measured on one forum corpus with thread-level subject labels, and its size on other corpora is not known.

**Validator.** The AP1 assumption that thread labels describe posts accurately is correctly supported by G2 and G6. The 'where measured so far' part is outdated: a later letters-corpus study measured the same loss (18.0 points), so the single-corpus answer is incomplete. The gold needs revision, not new point evidence.

- Revise `gold.reference_answer`: Says the loss has been measured on one forum corpus only. A later study (S1, P13/P15/P18) measured the same topic-matched loss on a municipal letters corpus, so 'so far' is answered incompletely.
  - Proposed: Topic-matched evaluation assumes that the thread subject labels describe each post's subject accurately; a mislabel would make a pair look topic-matched when it is not. The loss under topic matching was measured on the Harbor forum corpus with thread-level subject labels. A later study also measured it on a municipal letters corpus with subject-line categories, where the character-trigram verifier fell 18.0 points under subject matching. Whether other corpora show a loss of similar size is unknown.
- Revise `gold.points AP2`: Covers only the forum corpus; omits the letters-corpus measurement (P15, with G3 for the forum result) that answers 'where measured so far'.
  - Proposed: AP2: The loss under topic matching has been measured on the Harbor forum corpus with thread-level subject labels (G3), and on a municipal letters corpus with subject-line categories, where the character-trigram verifier fell 18.0 points (P15).
- Revise `gold.qualifications QL1`: Says size elsewhere is unknown without noting that one further corpus has now been measured, and that its labels and category count differ.
  - Proposed: Beyond the Harbor forum corpus and the municipal letters corpus, whether other corpora show a loss of similar size is unknown. The letters corpus uses subject-line categories with only 12 categories, so its result may not transfer to forum threads.
- Reading: Topic Leakage in Pairwise Authorship Verification (S3), which used the Harbor forum corpus with thread-level subject labels.: Labels must accurately describe each post's subject, since a mislabel makes a pair look topic-matched when it is not. The accuracy loss was measured only on the one Harbor forum corpus.

Decision (Aditya): 

## H03_Q14 REVISE_GOLD

**Question.** What evidence bears on whether masking content words makes a verifier's accuracy reflect writing style more closely than unmasked character features do?

**Gold answer.** The main evidence is that the masked verifier lost much less accuracy between mixed-topic and topic-matched pairs than the unmasked verifier did, together with a worked example in which two authors who both wrote about a school board vote were rejected on remaining tag differences. The paper calls this an inference that goes somewhat beyond the evidence, since the drop does not directly measure how much any score depends on vocabulary. A competing reading, that masking also removes shared register and genre cues, is not ruled out, and masking may discard some style too.

**Validator.** The gold is accurate for the forum study but incomplete for a question asking what evidence bears on the claim generally. The letters replication (S1) shows the same pattern and is omitted. The gold needs the broadened point and the added qualifications.

- Revise `gold.reference_answer`: The question asks what evidence bears on the claim generally, and the reading covers all three studies. The answer gives only the forum study (S2) and omits the letters replication (S1), which shows the same masked-vs-unmasked pattern on a second corpus.
  - Proposed: The main evidence is that the topic-masked verifier loses much less accuracy under topic matching than the unmasked character-trigram verifier, on a forum corpus (6.5 vs 28.5 points) and on a municipal letters corpus (5.5 vs 18.0 points). Within the forum study, two different authors who both wrote about a school board vote had their content words masked, and the masked verifier rejected the pair on remaining tag differences. The paper calls this an inference that goes somewhat beyond the evidence, since the drop does not directly measure how much any score depends on vocabulary. A competing reading, that masking also removes shared register and genre cues, is not ruled out, and masking may discard some style too.
- Revise `gold.points AP1`: AP1 is limited to the forum study. The letters replication (P18, P20) shows the same masked-vs-unmasked drop comparison on a second corpus, which the question's general wording covers.
  - Proposed: AP1: The topic-masked verifier lost much less accuracy between mixed-topic and topic-matched pairs than the unmasked character-trigram verifier did, on the forum corpus (6.5 vs 28.5 points; G1) and on the letters corpus (5.5 vs 18.0 points; P18). Either corpus is enough to state the pattern.
- Revise `gold.qualifications`: The gold lacks limits stated in the new passages: the style/topic word-class split is a working assumption, a shared formulaic closing survives masking, and the effect size and remaining gap vary by corpus.
  - Proposed: QL4: The split of function words, punctuation and tags (style) versus content words (topic) is a working assumption, not an established fact, and some style may be lost through content words (P08). QL5: A shared formulaic closing with no content words survives masking and can drive a same-author error, so the masked score does not reflect style alone (P19). QL6: The effect was measured on two corpora with different drop sizes (forum 6.5 vs 28.5; letters 5.5 vs 18.0), the letters study had few subject categories, and the register explanation for its remaining gap is untested (P20).
- Reading: Across the forum masking study (S2), the letters replication (S1), and the unmasked baseline in the topic leakage study (S3): The masked verifier loses far less accuracy under topic matching in both corpora (forum 6.5 vs 28.5 points; letters 5.5 vs 18.0). Masking also discards some style, and the style claim is not directly measured.

Decision (Aditya): 

## H04_Q02 REVISE_GOLD

**Question.** Can an argument be persuasive without being sound, or sound without being persuasive, and how should rating questions be designed to capture each property separately?

**Gold answer.** Yes, in both directions. A persuasive argument may be unsound when fluent prose carries the reader past a gap in the reasoning, and a sound argument may leave a reader unmoved when its steps are correct but its prose is flat. Each property therefore needs its own question, such as a graded persuasiveness rating and a yes or no soundness question.

**Validator.** The gold's core claims are correct and supported by this study and general passages. It omits a needed limit: lay soundness answers indicate reasoning judgments rather than verify them, and may miss flaws. Add that qualification. No new evidence is needed.

- Revise `qualifications`: The gold has no qualifications, yet it cites G7 and G8, which limit what the yes/no soundness answer shows. A correct answer on rating design must keep this limit: lay soundness answers are indications, not verified checks, and lay raters may miss flaws.
  - Proposed: Add qualification AQ1: A lay rater's yes or no soundness answer indicates their judgment of the reasoning; it is not a verified check, and lay raters may miss flaws a careful reader would find (evidence G7, G8).
- Reading: General concepts of persuasiveness and soundness, and how rating questions should separate them: Yes, the two can come apart both ways: fluent text can persuade without sound reasoning, and sound text can leave readers unmoved. Ask a graded persuasiveness question and a separate soundness question, and report them apart.

Decision (Aditya): 

## H04_Q14 REVISE_GOLD

**Question.** How can independent annotators count reasoning defects in argument texts, and how is the distinction between a defect in a step and a false premise handled in that coding?

**Gold answer.** Two annotators trained on a written guide independently counted unsupported inferences in all sixty-four texts, then settled their disagreements by discussion. An unsupported inference is a step whose conclusion does not follow from the stated premises and which the text does not bridge with another premise. The guide counts defects in a step but not false premises, so a text with a false premise is not counted for that premise.

**Validator.** The gold's procedure and step-versus-premise rule are supported by S2 evidence, and P07, P10 and P11 add support for the annotator procedure. But the gold omits the rule that every unsupported step is counted and counts can exceed one, which G7 and G8 state. Revise to add it.

- Revise `gold.reference_answer`: Omits that the guide counts every unsupported step a text contains, not only the one intended flaw, so counts can exceed one per text. G7 and G8 are cited but used in no point.
  - Proposed: Two annotators trained on a written guide independently counted every unsupported inference in all sixty-four texts, so a text can receive more than one count, then settled their disagreements by discussion. An unsupported inference is a step whose conclusion does not follow from the stated premises and which the text does not bridge with another premise. The guide counts defects in a step but not false premises, so a text with a false premise is not counted for that premise.
- Revise `gold.points (new point AP4)`: No point covers the counting rule that every unsupported step is counted and counts can exceed one per text; the unjustified list only rules out the opposite.
  - Proposed: AP4: The guide counts every unsupported step a text contains, not only the one intended flaw, so counts can exceed one per unsound text. evidence_sets: [["G7","G8"]]
- Reading: Annotator coding of reasoning defects in the replication study (S2, Do Polished Fallacies Still Persuade?): Two trained annotators count each unsupported inference: a step whose conclusion does not follow from stated premises and is not bridged. Every such step is counted, and a false premise is not counted.

Decision (Aditya): 

## H05_Q04 AMBIGUOUS

**Question.** What has been measured about how often published computational analyses reproduce, and how far do those measurements reach across research fields?

**Gold answer.** Thirty of the sixty sampled headline values reproduced, a rate of 50.0 %. The measurement covered applied ecology and applied epidemiology. The 50.0 % rate is specific to that sample: articles from three publication years that name R or Python, rerun under an eight-hour budget that may have missed recoverable details.

**Validator.** The gold answers only the 2018 ecology and epidemiology audit. The question's "those measurements" across research fields also fits the collection-wide reading, with separate rerun and reconstruction studies at different rates. Gold covers one reading only.

- Reading: Rerun audit of 60 articles from applied ecology and epidemiology (S4): About half of headline values reproduced. Fully described methods reproduced at 83.3% versus 27.8% for partly described. Covers only ecology and epidemiology.
- Reading: Independent reconstruction of 80 articles from applied quantitative fields, 2019-2021 (S1): A researcher rebuilding from text succeeded 25% to 70% across checklist score bands. Shared data raised success in every band. Covers applied quantitative fields broadly.
- Reading: Rerun of 15 archived pipelines in statistical, image and simulation fields under three declaration methods (S2): Reruns matched 90% with lock files, 70% with text versions, 40% with no versions. Covers statistical, image and simulation fields, not ecology or epidemiology.</br>

Decision (Aditya): 

## H05_Q08 EXTEND_EVIDENCE

**Question.** How can judgments about whether a methods section is complete be made reliably, and what independence problem arises if the coders are also the investigators?

**Gold answer.** Completeness was judged by two coders against a stated criterion, namely whether the methods state software, versions, parameter settings and processing steps, and disagreements were settled by discussion. The coders were the study's authors, so the completeness coding was not independent of the study question.

**Validator.** The gold is correct for the reruns audit. P06 restates the two-coder, discussion-settled procedure and P09 implies the coding was not independent, so both add support. P11 misdescribes the audit as single-pass; the primary source governs, so the gold stands.

- Reading: General practice for judging methods-section completeness, and the independence problem when coders are the study's authors (reruns audit, S5; checklist refinement, S1): Use an explicit completeness criterion applied by two coders, settling disagreements by discussion, or count checklist items met. If authors code, coding may not be independent of the study question, so borderline articles may be coded in either direction.
- Contradicts (H05_PaperC): Secondary paper says the 2018 audit judged completeness in a single pass, conflicting with the primary source's two coders.

Decision (Aditya): 

## H05_Q12 REVISE_GOLD

**Question.** What could journals require from authors about methods reporting so that a published computation can be rerun from the text?

**Gold answer.** Journals could ask authors to state parameter settings, not only the software name. This is an inference that has not been tested as an intervention, so whether it would raise the reproduction rate is unknown.

**Validator.** The parameter-settings point (AP1) is correct and P01 restates it for the same audit. The question asks what journals could require, and P17 adds checklist-at-submission and codebook proposals the gold omits, so the gold needs a revision, not just an extension.

- Revise `gold.reference_answer and gold.points (AP1 and QL1 kept)`: The question asks what journals could require, but the gold gives only the parameter-settings item. P17 (checklist study) proposes two further journal-level requirements that the gold omits.
  - Proposed: Journals could ask authors to state parameter settings and processing order, not only the software name (2018 audit). They could also ask for the reporting checklist items at submission, with the score used as a pre-publication check, and for a codebook with any shared data (checklist study). These are untested proposals; whether they would raise the reproduction rate is unknown.
- Revise `gold.points (new point AP2)`: P17 supports a second journal-requirement point that the gold does not state. It is hedged as a proposal beyond the evidence, so the qualification must be kept.
  - Proposed: AP2: Journals could ask for the reporting checklist items at submission and use the score as a pre-publication check, and could require a codebook with shared data. Support: P17 (checklist study). Qualification: the study presents this as a proposal for testing, not an established requirement; it would not certify that a headline value can be rebuilt.
- Reading: Practices journals could require from authors so a published computation can be rerun from the text (proposals from the 2018 audit and the checklist study): Ask authors to state parameter settings and processing order, not only software names; record seeds and full environment; use a reporting checklist at submission and require a codebook with shared data. These are untested proposals.

Decision (Aditya): 

## H06_Q15 REVISE_GOLD

**Question.** How do replicated, unreplicated and contested findings differ in definition, and how does the status of an unreplicated finding differ from that of a contested one?

**Gold answer.** Replicated findings are reproduced by at least one later independent study before the window closes. Contested findings are disputed in a published reply or correction. Unreplicated findings are the remaining group, with no reproduction and no published dispute before the window closes. Unreplicated findings differ from contested ones because no published work disputes them, so their status is untested rather than doubted.

**Validator.** The three definitions and the untested-versus-doubted contrast hold, and P16 restates the definitions. The gold omits that group membership is fixed when the window opens, which a correct answer must state. So the gold needs revision, not new evidence.

- Revise `qualifications`: The gold defines groups by reproduction or dispute 'before the window closes', but P05 and P14 say membership is fixed when the window opens. A finding reproduced later in the window stays unreplicated or contested under the study's grouping, so the gold's definitions alone would misclassify it.
  - Proposed: Group membership is fixed when the observation window opens; a finding reproduced or disputed later in the window stays in the group it had at the start.
- Reading: Definitions of replicated, unreplicated and contested findings, and the status of unreplicated versus contested findings, as given in the lag studies: Replicated: reproduced by a later independent study within the window. Contested: disputed in a published reply or correction. Unreplicated: neither. Unreplicated findings are untested rather than doubted, since no published work disputes them.

Decision (Aditya): 

## H06_Q16 UNRESOLVED

**Question.** When findings are classified as replicated or contested during a multi-year observation window, should the classification be updated when a later reproduction or dispute appears?

**Gold answer.** The study did not update classifications: group membership was fixed when the observation window opened, so a finding reproduced or disputed later stayed in the group it started in. This fixed grouping limits the group comparisons, which describe the groups as they stood at the start.

**Validator.** The gold is backed by explicit fixed-at-opening statements (G1–G3). But P02, same study, defines replicated as reproduced before the window closes, which conflicts with those statements. The source's own criteria are inconsistent, so the gold cannot be cleanly confirmed or revised.

- Reading: Practice for updating replicated or contested classifications within the multi-year window, as set out in the first revision-lag study's method: No update: group membership was fixed when the window opened, so a later reproduction or dispute did not move a finding into another group.
- Contradicts (H06_PaperB): Same study defines replicated as reproduced before the window closes, which conflicts with membership fixed at window opening.

Decision (Aditya): 

## H06_Q22 REVISE_GOLD

**Question.** Can a finding that has been independently reproduced stay out of general reference articles throughout a three-year window, and what features of article coverage might account for that?

**Gold answer.** Yes. One replicated field-ecology finding, reproduced by a later independent study, had no citing edit in 36 months. The paper attributes this to its topic having only a stub article that no editor extended.

**Validator.** The gold's yes-answer and stub-article explanation stand, and no new passage supports the case point. Passages P14 and P16 show that replicated grouping is fixed at window opening, a qualification the gold lacks.

- Revise `qualifications`: The gold omits that 'replicated' is assigned as of the window opening. P14 and P16 state that a finding reproduced later in the window stays in its original group, so the case's reproduction may fall outside the replicated group as defined in the study.
  - Proposed: Replicated status is fixed when the 36-month window opens; a reproduction that occurs later in the window does not move the finding into the replicated group, so the case describes a finding that was reproduced but classed by its status at window opening.
- Reading: Whether a replicated finding can stay out of reference articles over the 36-month window, and the coverage features that explain it: Yes. One replicated field-ecology finding had no citing edit in 36 months because its topic had only a stub no editor extended. Uptake tracked active editor groups.

Decision (Aditya): 

## H07_Q05 REVISE_GOLD

**Question.** How does a graph browser compare with keyword search on multi-step literature questions, and could faster answering alone account for any difference?

**Gold answer.** On indirect questions the graph browser was correct in 72.5 % of answers, against 37.5 % for keyword search. The graph browser was also faster on those questions, with medians of 298 s against 412 s, but the time difference alone does not separate the two explanations. The paper attributes the gain to following typed edges rather than to faster reading, and it calls this an inference that it did not isolate from other features of the graph.

**Validator.** Core answer and points are correct; passages confirm the scores and medians. The gold omits the study's stated limits (one corpus, unchecked edge precision, small groups, competing stopping explanation), so add QL2. No new evidence needed.

- Revise `qualifications (add QL2)`: The gold omits limits the 2019 study itself states: a single corpus, typed edges added without a precision check, small participant groups, and a competing stopping-behaviour explanation that is not excluded (P01, P11, P13).
  - Proposed: QL2: The result rests on one corpus, on typed edges added without a precision check, and on small groups of participants. A competing explanation, that keyword users stopped searching, is not excluded.
- Reading: The 2019 controlled user study comparing a typed graph browser with keyword search (S3).: Graph browser scored 72.5% vs 37.5% on indirect questions, and no clear gap on direct ones. It was also faster, but the timing gap alone does not separate the explanations.

Decision (Aditya): 

## H07_Q10 REVISE_GOLD

**Question.** How can a user study comparing graph browsing with keyword search on literature questions be arranged to control for participant assignment and question difficulty, and how can its answers be scored?

**Gold answer.** Participants were assigned to the two interfaces at random. Each participant answered four direct and four indirect questions drawn from pools of direct and indirect questions, and each answer was scored by two raters against an answer key. The paper treats the answer key as correct and the questions within each type as comparable in difficulty as assumptions its own data cannot check, so the design does not establish control for question difficulty.

**Validator.** The gold's points on random assignment, question pools and two-rater scoring are supported by G1–G3. The gold omits the definition of indirect questions, which a restating passage (P15) supplies. Other passages are results or other studies.

- Revise `gold.points (new point AP4)`: The question asks how the study was arranged. The gold omits how the question types were defined, which P15 (restating the same study) gives.
  - Proposed: AP4: Indirect questions were defined as those needing two or more typed edges through an intermediate entity; direct questions were the other type. Evidence: G2 plus P15 quote 'In that study, an indirect question is one that needs two or more typed edges through an intermediate entity.'
- Reading: Design of the typed-graph vs keyword search user study (S4), as the only source describing how such a study was arranged and scored: Forty graduate researchers were split between-participants, twenty per interface. Questions were direct or indirect, with indirect meaning two or more typed edges. Answers were scored correct or not against an answer key.

Decision (Aditya): 

## H07_Q20 REVISE_GOLD

**Question.** How do a language model alone, keyword retrieval followed by a language model, and a path-grounded language model compare on indirect literature questions, and how was each answer graded?

**Gold answer.** Two graders, blind to system, scored each answer as correct or incorrect and flagged any answer containing an unsupported claim; an answer counted as correct only when both graders graded it fully correct. On indirect questions the graph-grounded system was correct in 80.0 % of cases, against 46.7 % for the language model alone and 53.3 % with keyword retrieval.

**Validator.** The gold's correctness figures and grading rule are supported by the paper, and Table 1 gives a second source for AP2. But the question asks how the systems compare, and the study also reports indirect unsupported-claim rates the gold omits. The gold also lacks the causal and missing-edge limits.

- Revise `gold.reference_answer`: The question asks how the three systems compare and how answers were graded. The answer gives only indirect correctness and omits the unsupported-claim comparison that the same study reports and that the grading flags.
  - Proposed: ...On indirect questions the graph-grounded system was correct in 80.0 % of cases, against 46.7 % for the language model alone and 53.3 % with keyword retrieval, and unsupported claims occurred in 16.7 %, 63.3 % and 43.3 % of answers respectively.
- Revise `gold.points (new point AP3)`: No point covers the indirect unsupported-claim comparison. P13 states it for all three systems, and P14 repeats it in table form. Both are new evidence, so this point needs them added to the gold evidence.
  - Proposed: AP3: On indirect questions, unsupported claims occurred in 63.3 % of answers from the language model alone, 43.3 % with keyword retrieval and 16.7 % with the graph-grounded system. Evidence: P13 (add as gold evidence); P14 optional.
- Revise `gold.qualifications`: The gold states no limits. The study says the design cannot show that path citation alone caused the gain (P03, P18), and the correctness figure does not show behaviour when the graph lacks a needed relation, where the system still gave a flagged, unsupported link (P17).
  - Proposed: The design cannot separate path citation from the prompt restriction, so the gain is not shown to come from path citation alone. The indirect correctness figure does not cover questions where the graph lacks a needed relation; in one such case the system still gave a link that graders flagged as unsupported.
- Reading: The language-model paper's comparison of three answer systems on 30 indirect questions, including how answers were graded: Correct on indirect questions: LM alone 46.7%, keyword then LM 53.3%, graph-grounded 80.0%. Unsupported claims: 63.3%, 43.3%, 16.7%. Two blinded graders scored each answer.

Decision (Aditya): 

## H07_Q26 REVISE_GOLD

**Question.** What should literature assistants show users for claims about how methods, findings, authors and concepts are linked, and what should they report about how reliable those claims are?

**Gold answer.** Literature assistants should show path-level citations for relational claims, meaning the typed edges a claim depends on with the sentence supporting each edge, and should expose typed relations between entities rather than only ranked documents. They should also report unsupported-claim rates by question type, since an overall rate would hide the difference between direct and indirect questions. The path-level recommendation holds only if the path account holds, and the typed-relation recommendation is an inference that does not follow for every literature task.

**Validator.** The gold's three points are supported by the cited evidence and remain correct. New passages add two limits the gold lacks: the two-edge depth cap and unchecked edge precision. No new supporting evidence is needed.

- Revise `qualifications`: The gold omits that the path procedure only covers chains of up to two typed edges (P16); relational claims needing three or more edges fall outside the tested recommendation.
  - Proposed: QL3: The path-level recommendation was tested only for chains of up to two typed edges; indirect questions needing three or more edges were outside the procedure and are not covered.
- Revise `qualifications`: The gold omits that the typed edges used for the indirect-question result were added without a precision check (P04, P10), so the reliability of the relations underlying AP2 is untested.
  - Proposed: QL4: The typed-relation result rests on edges added without a precision check, so the reliability of the relations an assistant would display is not established.
- Reading: Recommended practice for literature assistants: showing links between methods, findings, authors and concepts, and reporting how reliable those links and answers are: Show a path of typed edges, each with its supporting sentence, for relational claims. Report unsupported-claim rates by question type, and edge precision per relation type with sample-size caveats.

Decision (Aditya): 

## H08_Q07 AMBIGUOUS

**Question.** What should evaluations of inspirational search record beyond the results judged, and why?

**Gold answer.** Evaluations need more than the results judged and should record the user's goal state at the time of the search. The reason given is that whether a result inspires may depend on the user's readiness to accept a return that changes the problem, and a relevance label that ignores this state cannot tell an open user from one who is not. This reading is only a suggestion that goes somewhat beyond the diary evidence and should be tested before it is adopted.

**Validator.** Gold is correct for the diary study. The logged-sessions study (P19, P20) recommends different records for the same general question, so two materially different answers fit; the gold covers one.

- Reading: Recommendation from the diary study on inspirational search: what evaluations should record and why: They should record the user's goal state at the time of the search, because the same result may inspire a user open to change but not one who is not, and relevance labels cannot tell these apart.
- Reading: Recommendation from the logged-sessions study on inspiration in clicks: post-session reports added to engine evaluations: They should add post-session reports of the kind of search, because lab inspiration scores and clicks do not show whether a user took something from the results beyond the click.

Decision (Aditya): 

## H08_Q17 REVISE_GOLD

**Question.** Should a higher lab inspiration score for a search engine be expected to mean more exploratory engagement by users, and what would need to be tested?

**Gold answer.** The expectation is not established. The earlier study offered it as a reasonable expectation it had not tested, and a test would need to measure engagement in real sessions. A logged-session study later found that the diversity-ranked page did not draw more exploratory engagement than the keyword page, but this holds only for these two engines, these two query families and a click-based measure, and the null may partly reflect that measure.

**Validator.** The core answer holds: the lab study only expected the link, and logged sessions found no extra click-based exploration. But the gold omits the test requirements the question asks for, which G11 and P15 state. Add a point for them.

- Revise `gold.points (new point AP4)`: The question asks what would need to be tested, but the gold gives only the real-session requirement (AP2). The gold's own evidence G11 says future tests should measure engagement beyond clicks on lower ranks and run on platforms other than the one studied, and P15 says results should be reported by query family. None of these test requirements appear in any gold point.
  - Proposed: AP4: A test of this expectation should measure engagement beyond clicks on lower ranks, report results separately by query family, and be run on platforms other than the one studied. Evidence: G11; P15.
- Reading: Whether a higher lab inspiration score should be expected to mean more exploratory engagement, across the judging study and the logged-session follow-up: Not supported. The lab study only inferred it. Logged sessions found no extra click-based exploration on the higher-scoring page. Tests need real sessions, non-click measures, other platforms, and per-query-family reporting.

Decision (Aditya): 

## H08_Q20 REVISE_GOLD

**Question.** How can exploratory engagement be measured from logged clicks in a search study?

**Gold answer.** A session is exploratory when the user clicks at least one result ranked 11 to 20. The share of exploratory sessions is the percent of sessions that contain at least one such click.

**Validator.** The gold's two points are correct and sourced from the study. The study explicitly calls the click rule a proxy with platform-specific logs, which the gold omits. Add that qualification. No new evidence entries are needed.

- Revise `qualifications`: The gold lists no qualifications, but the study calls the click rule only a proxy that uses one platform's logs and can miss inspiration from top-ranked results.
  - Proposed: Add qualification: The click rule is a proxy that uses only logged clicks and their ranks on one platform; a session with no click on ranks 11 to 20 may still be inspiring, so the measure can miss inspiration in the top results.
- Reading: The logged-session study 'Does Inspiration Show in the Clicks?' and its click-based exploration measure: A session counts as exploratory if it has at least one click on a result ranked 11 to 20, using logged clicks and their ranks.

Decision (Aditya): 

## H08_Q24 REVISE_GOLD

**Question.** How does inspiration in a search session relate to the clicks a user makes on lower-ranked results, and what does that suggest about click-based measures of exploration?

**Gold answer.** Inspiration can occur without a click on a lower-ranked result: one participant was inspired by the top result and never clicked past the first page. Exploration as defined by clicks is therefore not the same as inspiration, so a click-based measure of exploration is a proxy that may miss inspiration in the top results, though one example cannot establish this.

**Validator.** The gold is correct but incomplete: same-study passages P13 and P18 report that the more-inspiring page drew no more ranks 11-20 clicks, a point the gold omits. P04 also supports AP4.

- Revise `gold.reference_answer and gold.points`: The gold answers only from the single inspiring-example evidence. It omits the same study's aggregate finding, which bears on how inspiration relates to clicks: the page with higher inspiration value did not draw more clicks on ranks 11-20.
  - Proposed: Add point AP5: across both query families, the diversity-ranked page (higher lab inspiration value) did not draw more clicks on ranks 11-20 than the keyword page, so click-based exploration did not track the inspiration score in these logged sessions (P13, P18). Keep the single-example point and the hypothesis qualification that one example cannot establish that clicks miss top-result inspiration.
- Revise `gold.points AP4 evidence_sets`: AP4 rests only on G8. P04, a passage from the same study, states that the click measure may miss inspiration that happens in the top results, so it is a further way to support AP4.
  - Proposed: Add P04 as an alternative support for AP4: "We discuss why the click measure may miss inspiration that happens in the top results." Keep the hypothesis wording; do not state it as established.
- Reading: The logged-sessions study 'Does Inspiration Show in the Clicks?' on how inspiration relates to clicks on ranks 11-20 and what that means for click-based exploration measures: Clicks on ranks 11-20 did not track inspiration: the diversity page drew no more exploration, and inspiring sessions can occur with no lower-rank click. Click measures may miss top-result inspiration, so they are a proxy; pair them with post-session reports.

Decision (Aditya): 

## H09_Q19 REVISE_GOLD

**Question.** What should indexers publish so that site operators can act on opt-outs against their crawlers?

**Gold answer.** Indexers that want their opt-outs honoured should publish the crawler names they use, so that operators can act on them. The paper presents this as an inference from its finding that operators cannot act on a crawler they cannot name, and it applies to indexers that crawl public sites.

**Validator.** No new passage directly states the recommendation, so no new point evidence. Several passages add limits the gold omits: the inference is untested, sample-bound, and indifference remains open. The qualification should be expanded.

- Revise `qualifications QL1`: The gold notes the recommendation is an inference, but omits that it is untested, rests on a 24-interview sample with no population rates, and that indifference to indexing is an open alternative explanation (P07, P08, P10, P11).
  - Proposed: The paper presents this as an inference from its finding that operators cannot act on a crawler they cannot name. It applies to indexers that crawl public sites. The inference is untested, rests on 24 interviews with no population rates, and the interviews cannot exclude indifference to indexing as an alternative explanation.
- Reading: Recommended practice for indexers, as inferred in the operator interview study (S2): Indexers that want their opt-outs honoured should publish the crawler names they use, so operators can identify and act on them.

Decision (Aditya): 

