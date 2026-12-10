# Evidence-set audit (validation v1, 113 proposals)

Question per set: do the listed passages, read alone, state the gold point? Write pass or fail.
Sample: 30 sets, 3 per group, random.Random(20261210). Claude's read of the sample: 29 pass, 1 fail (V058),
so by the advisor's rule all 113 need review. Claude's read is a model read, not the author's.

## V001 H01_Q02 AP1

**Point.** The single-vector scorer compares two texts through one pooled vector each, with relevance given by the dot product of the query vector and the document vector.

- H01_PaperC: The single-vector scorer pools all token vectors of a text into one vector, and relevance is the dot product of the query vector and the document vector.

Claude (sample only): 

Aditya: 

## V002 H01_Q05 AP1

**Point.** On single-topic documents the late-interaction scorer reached 71.0% recall at 10 against 70.2% for the single-vector scorer, a gap of 0.8 points that the paper does not read as a clear advantage.

- H01_PaperA: the two scorers were close on single-topic passages
- (already gold) On the single-topic subset the late-interaction scorer reached 71.0 % recall at 10 against 70.2 % for the single-vector scorer, a gap of 0.8 points.

Claude (sample only): 

Aditya: 

## V003 H01_Q06 AP1

**Point.** The late-interaction index held 210 vectors per multi-topic document, against one vector per document for the single-vector index.

- H01_PaperA: On multi-topic documents the late-interaction scorer is ahead by 16.2 points at recall at 10, and it stores 210 vectors per document against one.

Claude (sample only): 

Aditya: 

## V004 H01_Q06 AP1

**Point.** The late-interaction index held 210 vectors per multi-topic document, against one vector per document for the single-vector index.

- H01_PaperC: In *Token Matching Versus Pooled Vectors on Multi-Topic Passages* (2020), the late-interaction scorer held 96 vectors per single-topic document and 210 per multi-topic document, against one vector per document for the single-vector index.

Claude (sample only): 

Aditya: 

## V005 H01_Q09 AP2 (sample)

**Point.** The clinical replication used one shared encoder on one clinical guideline collection, with 200, 150 and 100 queries across its two-topic, three-topic and four-or-more-topic subsets.

- H01_PaperB: Both scorers share one encoder and neither is retrained.
- H01_PaperB: This paper repeats the comparison between a late-interaction scorer and a single-vector scorer on a clinical guideline collection.
- (already gold) From these groups 200, 150 and 100 queries were sampled, giving the two-topic, three-topic and four-or-more-topic subsets.

Claude (sample only): pass

Aditya: 

## V006 H01_Q09 AP3

**Point.** The briefing benchmark used one encoder and one policy briefing corpus, with 250 queries per subset.

- H01_PaperC: We compare three scorers on a labelled policy briefing corpus, using single-topic and multi-topic subsets
- H01_PaperC: The results come from one encoder and one corpus
- (already gold) Each subset contains 250 queries.

Claude (sample only): 

Aditya: 

## V007 H01_Q18 AP1

**Point.** On multi-topic documents, the earlier study reported 64.5 % recall at 10 for the late-interaction scorer against 48.3 % for the single-vector scorer.

- H01_PaperB: An earlier study, Token Matching Versus Pooled Vectors on Multi-Topic Passages, reported that on multi-topic documents late interaction reached 64.5 % recall at 10 against 48.3 % for the single-vector scorer, on one passage collection.

Claude (sample only): 

Aditya: 

## V008 H01_Q18 AP2 (sample)

**Point.** The earlier study's figures came from one passage collection.

- H01_PaperB: An earlier study reported such a gap on one passage collection with three topic categories
- (already gold) The experiments use the Harbor Passage Set, a collection of public-service passages with relevance labels and topic labels assigned by annotators.

Claude (sample only): pass

Aditya: 

## V009 H01_Q22 AP1 (sample)

**Point.** Cluster-pooled late interaction groups a document's token vectors by topic cluster and averages each cluster into one vector.

- H01_PaperC: averages a document's token vectors within each topic cluster and keeps at most four vectors per document

Claude (sample only): pass

Aditya: 

## V010 H01_Q22 AP2

**Point.** Cluster-pooled late interaction keeps at most four vectors per document, and this cap bounds per-document storage however long the document is.

- H01_PaperC: keeps at most four vectors per document
- (already gold) The cap bounds the per-document storage however long the document is, and it is the one design choice that controls how much of the token-level detail is retained.

Claude (sample only): 

Aditya: 

## V011 H01_Q24 AP2

**Point.** Query latency was the mean time to score one query against the index, timed on one machine with a warm index over 250 queries in each subset.

- H01_PaperC: mean query latency on one machine with a warm index
- (already gold) It was timed on one machine with a warm index, over 250 queries in each subset.

Claude (sample only): 

Aditya: 

## V012 H02_Q01 AP3

**Point.** Graded practice gives a partly on-topic document a place of its own, a marginal level, whereas binary practice has no category for it and must place it on one side of the relevant boundary.

- H02_PaperB: graded labels keep partial usefulness from marginal documents that are partly on topic and that binary labels discard.

Claude (sample only): 

Aditya: 

## V013 H02_Q02 AP2

**Point.** The consensus label is the label that a third reviewer confirms after the two assessors' labels differ.

- H02_PaperA: disagreements were settled by a third reviewer to form a consensus label.

Claude (sample only): 

Aditya: 

## V014 H02_Q03 AP2

**Point.** Twelve retrieval systems were used in the ranking comparison.

- H02_PaperA: their labels kept the ranking of twelve systems closer to the consensus ranking on both topic sets.

Claude (sample only): 

Aditya: 

## V015 H02_Q15 AP1 (sample)

**Point.** In this study, graded practice's advantage over binary practice was larger on question-answer data than on forum threads, on both rank correlation and relevant-document recovery.

- H02_PaperB: On both forum subsets, graded practice brought system rankings closer to the reference and recovered more of its relevant documents, with the larger gains on the question-answer subset.

Claude (sample only): pass

Aditya: 

## V016 H02_Q16 AP4

**Point.** Currency mismatch means the information in the document is out of date for the query's purpose.

- (already gold) | Currency mismatch | Information is out of date for the query's purpose | A guide to a tax rule that has since been replaced |
- H02_PaperC: | currency mismatch | 9 | 13 |

Claude (sample only): 

Aditya: 

## V017 H02_Q17 AP1

**Point.** Topicality mismatch and completeness mismatch were the two largest reasons for disagreement on both topic sets.

- H02_PaperC: Topicality and completeness mismatch were the two leading reasons on both topic sets, but their order reversed between them.

Claude (sample only): 

Aditya: 

## V018 H02_Q18 AP1

**Point.** Source credibility and currency together made up about a quarter of the coded cases in both topic sets.

- H02_PaperC: But the share of source credibility and currency mismatch, about a quarter of coded cases in both sets, is a substantial part of disagreement that a topicality-only account does not cover.

Claude (sample only): 

Aditya: 

## V019 H02_Q19 AP1 (sample)

**Point.** Because a consensus label records only the verdict, it can hide that assessors differed on different criteria.

- H02_PaperC: We argue that disagreement combines several criteria, so a consensus label can hide them

Claude (sample only): pass

Aditya: 

## V020 H02_Q19 AP1

**Point.** Because a consensus label records only the verdict, it can hide that assessors differed on different criteria.

- H02_PaperC: The findings suggest that consensus labels can hide distinct criteria

Claude (sample only): 

Aditya: 

## V021 H02_Q21 AP1

**Point.** The four disagreement categories do not appear to sit on one ordered scale, because a document can fail on topicality, completeness, credibility or currency, and these failures are not ranked against one another.

- H02_PaperC: The coded reasons suggest that disagreement is better read as several distinct criteria, of which topicality is only one.
- (already gold) A document can fail on topicality, on completeness, on credibility, or on currency, and these failures are not ranked against one another.

Claude (sample only): 

Aditya: 

## V022 H02_Q21 AP1 (sample)

**Point.** The four disagreement categories do not appear to sit on one ordered scale, because a document can fail on topicality, completeness, credibility or currency, and these failures are not ranked against one another.

- H02_PaperC: Two of them concern the match between the document and the query's content.
- (already gold) A document can fail on topicality, on completeness, on credibility, or on currency, and these failures are not ranked against one another.

Claude (sample only): pass

Aditya: 

## V023 H02_Q24 AP2

**Point.** The case shows that trust in the source can separate judgments even where the content matches the query, since the groups disagreed without disagreeing about the topic.

- H02_PaperC: Assessors who gave a relevant label often named a second doubt, such as whether the source could be trusted, even when they had accepted the document's content.
- (already gold) The blog post and archive article cases fit the reading: in each, the two groups disagreed without disagreeing about the topic.

Claude (sample only): 

Aditya: 

## V024 H02_Q27 AP1

**Point.** Consensus-based test collections assume that any qualified assessor could have produced the same labels, so the identity of the assessor is taken not to matter, and this assumption is seldom tested.

- H02_PaperC: The usual defence is to assume that assessors can be substituted for one another, and disagreement studies test that assumption by measuring how often labels differ.
- (already gold) This assumption is seldom tested.

Claude (sample only): 

Aditya: 

## V025 H03_Q01 AP1

**Point.** A topic-matched pair is one in which both texts come from the same thread subject, whether or not they share an author.

- H03_PaperB: The topic-matched pairs are pairs in which both texts come from the same thread subject, for same-author and different-author pairs alike.

Claude (sample only): 

Aditya: 

## V026 H03_Q01 AP2

**Point.** A topic-matched set makes subject equal across same-author and different-author pairs, whereas mixed-topic pairs are drawn without regard to thread subject.

- H03_PaperB: The mixed-topic pairs are same-author and different-author pairs drawn without regard to thread subject.
- H03_PaperB: The topic-matched pairs are pairs in which both texts come from the same thread subject, for same-author and different-author pairs alike.

Claude (sample only): 

Aditya: 

## V027 H03_Q02 AP1

**Point.** Topic overlap is shared subject matter that carries no information about authorship, and the paper takes it to be different from stylistic similarity.

- H03_PaperA: a verifier can score well by recognising shared subject matter instead of shared style.
- (already gold) We take topic overlap to be shared subject matter that carries no information about authorship.

Claude (sample only): 

Aditya: 

## V028 H03_Q09 AP1

**Point.** The topic-masked representation replaces every content word with its part-of-speech tag.

- H03_PaperB: This paper proposes a topic-masked representation in which every content word is replaced by its part-of-speech tag, leaving function words, punctuation and tags.

Claude (sample only): 

Aditya: 

## V029 H03_Q09 AP2 (sample)

**Point.** Function words, punctuation and tags remain visible to the verifier.

- H03_PaperB: This paper proposes a topic-masked representation in which every content word is replaced by its part-of-speech tag, leaving function words, punctuation and tags.

Claude (sample only): pass

Aditya: 

## V030 H03_Q09 AP2

**Point.** Function words, punctuation and tags remain visible to the verifier.

- H03_PaperB: Every content word is replaced by its tag before features are extracted, so function words, punctuation and tags remain.

Claude (sample only): 

Aditya: 

## V031 H03_Q10 AP4 (sample)

**Point.** The function-word split is only approximate, because the paper infers from the function-word verifier's 13.0-point loss under topic matching that function words carry some topic information.

- (already gold) The earlier study's function-word verifier lost 13.0 points under topic matching, which we infer means that function words carry some topic information.
- H03_PaperB: the function-word split is only approximate

Claude (sample only): pass

Aditya: 

## V032 H03_Q12 AP1

**Point.** On mixed-topic pairs the topic-masked verifier reached 86.0 %, below the character-trigram verifier's 91.0 %.

- H03_PaperB: | character-trigram verifier | 91.0 | – | 62.5 | – |
- H03_PaperB: | topic-masked verifier | 86.0 | -5.0 | 79.5 | +17.0 |

Claude (sample only): 

Aditya: 

## V033 H03_Q17 AP1

**Point.** Masking removes some content words that carry an individual's lexical habits, so it may discard some individual style.

- (already gold) Masking removes some content words that carry an individual's lexical habits.
- H03_PaperB: The masking may also discard some style, and the underlying question remains open.

Claude (sample only): 

Aditya: 

## V034 H03_Q17 AP1

**Point.** Masking removes some content words that carry an individual's lexical habits, so it may discard some individual style.

- (already gold) Masking removes some content words that carry an individual's lexical habits.
- H03_PaperB: The representation may also discard some style, and the function-word split is only approximate.

Claude (sample only): 

Aditya: 

## V035 H03_Q17 AP1

**Point.** Masking removes some content words that carry an individual's lexical habits, so it may discard some individual style.

- (already gold) Masking removes some content words that carry an individual's lexical habits.
- H03_PaperB: It treats masking as removing only the topic group, and it allows that some style may also be lost through content words.

Claude (sample only): 

Aditya: 

## V036 H03_Q19 AP1

**Point.** The function-word split is only approximate: the earlier study's function-word verifier lost 13.0 points under topic matching, which the paper infers means function words carry some topic information.

- H03_PaperB: The representation may also discard some style, and the function-word split is only approximate.
- (already gold) The earlier study's function-word verifier lost 13.0 points under topic matching, which we infer means that function words carry some topic information.

Claude (sample only): 

Aditya: 

## V037 H03_Q20 AP1

**Point.** On letters, the topic-masked verifier lost less accuracy under subject matching than the character-trigram verifier.

- H03_PaperC: where the topic-masked verifier loses far less accuracy under subject matching than the character-trigram verifier.

Claude (sample only): 

Aditya: 

## V038 H03_Q22 AP1

**Point.** The character-trigram verifier reached 88.0% on mixed-subject letter pairs and 70.0% on subject-matched letter pairs.

- H03_PaperC: | Method | letters mixed-subject pairs | Δ letters mixed-subject pairs | letters subject-matched pairs | Δ letters subject-matched pairs |
- H03_PaperC: | character-trigram verifier | 88.0 | – | 70.0 | – |

Claude (sample only): 

Aditya: 

## V039 H03_Q22 AP2

**Point.** The topic-masked verifier reached 85.5% on mixed-subject letter pairs and 80.0% on subject-matched letter pairs.

- H03_PaperC: | Method | letters mixed-subject pairs | Δ letters mixed-subject pairs | letters subject-matched pairs | Δ letters subject-matched pairs |
- H03_PaperC: | topic-masked verifier | 85.5 | -2.5 | 80.0 | +10.0 |

Claude (sample only): 

Aditya: 

## V040 H03_Q24 AP1 (sample)

**Point.** A shared, subject-independent feature that masking does not remove, such as a closing containing no content words, can survive masking and link two letters.

- H03_PaperC: an error case shows how a shared formal closing can survive masking.
- (already gold) That closing contains no content words, so masking left it in place, and it supplied the features that linked the two letters.

Claude (sample only): pass

Aditya: 

## V041 H04_Q01 AP1

**Point.** Persuasiveness is how strongly an argument moves a reader toward its conclusion, as the reader experiences it.

- H04_PaperC: Persuasiveness is how strongly an argument moves a reader toward its conclusion, as the reader experiences it.

Claude (sample only): 

Aditya: 

## V042 H04_Q01 AP2 (sample)

**Point.** Soundness is whether an argument's premises are plausible and its conclusion follows from them, so that a reader who checked the reasoning would accept it.

- H04_PaperC: Soundness is whether the premises are plausible and the conclusion follows from them, so that a reader who checked the reasoning would accept it.

Claude (sample only): pass

Aditya: 

## V043 H04_Q07 AP1

**Point.** On the policy topic, polish raised persuasiveness by 1.7 points for unsound arguments.

- H04_PaperB: In the policy topic, it reported that polish raised persuasiveness more for unsound arguments than for sound ones, by 1.7 points against 0.9 points.

Claude (sample only): 

Aditya: 

## V044 H04_Q09 AP2

**Point.** The rise in the judged-sound share from polish was about as large for sound texts as for unsound texts on the policy topic.

- H04_PaperA: on the policy topic it did so about as much for sound texts as for unsound ones.

Claude (sample only): 

Aditya: 

## V045 H04_Q12 AP1 (sample)

**Point.** The texts were short argument texts.

- H04_PaperA: In a 2x2 rating experiment, sixty-four short argument texts in four classes, crossed with two topics, were rated by lay adults on a 7-point persuasiveness scale and a yes/no soundness question.

Claude (sample only): pass

Aditya: 

## V046 H04_Q12 AP4

**Point.** A replication used debate-society members, not formally trained in argument analysis, who rated the same sixty-four texts with the same rating design.

- H04_PaperB: It repeats the rating design on the same sixty-four texts with debate-society members, and it adds a coding of unsupported inferences in every text. The debate-society members were not formally trained in argument analysis, so the sample differs from the lay adults in population rather than in training.

Claude (sample only): 

Aditya: 

## V047 H04_Q15 AP1 (sample)

**Point.** Annotators' counts for polished and plain unsound texts were nearly identical, at 1.9 against 2.0 unsupported inferences in the policy topic and 1.7 against 1.8 in the science topic.

- H04_PaperB: Annotators counted between 1.7 and 2.0 unsupported inferences per unsound text, and at most 0.1 per sound text, in both topics.
- (already gold) | unsound, polished | 1.9 | -0.1 | 1.7 | -0.1 |
- (already gold) | unsound, plain | 2.0 | – | 1.8 | – |

Claude (sample only): pass

Aditya: 

## V048 H04_Q22 AP1

**Point.** Under the check-first instruction the model judged 39% of polished unsound policy texts sound, down from 66% in the full condition.

- H04_PaperC: and they changed when the model was asked to state and check each inference first.
- (already gold) On the policy topic the judged-sound share for that class fell from 66 % in the full condition to 39 %.

Claude (sample only): 

Aditya: 

## V049 H04_Q25 AP3

**Point.** In rating studies, another check is an independent count of unsupported inferences in each text, made by trained annotators apart from the ratings, so that ratings can be compared with the reasoning defects in the texts.

- H04_PaperB: Rating studies would gain from counting reasoning defects separately, so that prose effects and reasoning effects can be told apart.
- (already gold) Two annotators, trained on a written guide, independently counted unsupported inferences in all sixty-four texts.

Claude (sample only): 

Aditya: 

## V050 H05_Q05 AP1

**Point.** Public data were available for 30.0 % of the sampled articles, 40.0 % of ecology articles and 20.0 % of epidemiology articles.

- H05_PaperA: **Table 2.** Public data availability (%) by article group and sample context in the audit with reruns.
- H05_PaperA: | ecology articles (n = 30) | 40 |
- H05_PaperA: | epidemiology articles (n = 30) | 20 |
- H05_PaperA: | combined sample (n = 60) | 30 |

Claude (sample only): 

Aditya: 

## V051 H05_Q08 AP1

**Point.** Completeness was judged by two coders against a criterion requiring software, versions, parameter settings and processing steps, with disagreements settled by discussion.

- H05_PaperA: Description coding | two coders, disagreements settled by discussion
- (already gold) We call a methods section fully described when it states software, versions, parameter settings and processing steps so that the analysis could be rewritten from the text alone.

Claude (sample only): 

Aditya: 

## V052 H05_Q18 AP2 (sample)

**Point.** The pattern suggests that a lock file controls the library layer but not the system layer beneath it.

- H05_PaperB: We read this as evidence that a lock file controls the library layer but not the system layer beneath it.

Claude (sample only): pass

Aditya: 

## V053 H05_Q20 AP2

**Point.** The rebuild machines had no cache from the original analysis, so no earlier installed copy of a library could be reused and each rebuild depended on its declaration alone.

- H05_PaperB: rebuilt each declaration in two later operating system environments on machines with no cache from the original analysis.
- (already gold) No earlier installed copy of a library could therefore be reused, and each rebuild depended on its declaration alone.

Claude (sample only): 

Aditya: 

## V054 H05_Q22 AP1

**Point.** The declaration study's rates were 90.0 % for lock-file reruns, 70.0 % for text-version reruns and 40.0 % for reruns with no versions.

- H05_PaperB: Lock-file reruns matched in 90.0 % of cases, text-version reruns in 70.0 % and reruns with no versions in 40.0 %.

Claude (sample only): 

Aditya: 

## V055 H05_Q25 AP1 (sample)

**Point.** Reconstruction success rose across the checklist score bands, from 25.0 % in the low checklist band to 60.0 % in the medium band and 70.0 % in the high checklist band.

- H05_PaperC: | low checklist band | 40.0 | 20.0 | 25.0 |
- H05_PaperC: | medium checklist band | 80.0 | 40.0 | 60.0 |
- H05_PaperC: | high checklist band | 85.0 | 40.0 | 70.0 |

Claude (sample only): pass

Aditya: 

## V056 H05_Q25 AP3

**Point.** Shared data raised success by 20.0 percentage points in the low checklist band, 40.0 points in the medium band and 45.0 points in the high band, so the gain grew with the checklist score and was smallest in the lowest band.

- H05_PaperC: | low checklist band | 40.0 | 20.0 | 25.0 |
- H05_PaperC: | high checklist band | 85.0 | 40.0 | 70.0 |
- (already gold) Shared data raised success by 20.0 percentage points in the low checklist band, by 40.0 points in the medium band and by 45.0 points in the high band.

Claude (sample only): 

Aditya: 

## V057 H05_Q26 AP1

**Point.** In the low checklist band, the item most often missing was the parameter setting behind the main estimate.

- H05_PaperC: The item most often missing from that band was the parameter setting behind the main estimate.

Claude (sample only): 

Aditya: 

## V058 H05_Q27 AP1 (sample)

**Point.** Parameter settings behind the main estimate that the text leaves out can stop a rebuild from matching the published value.

- H05_PaperA: Most failed reruns appear to trace to parameter choices and processing steps missing from the text rather than to missing code, although the sample cannot settle this.

Claude (sample only): fail: Quotes the rerun audit (another study in the group), and only as a hedge; the point is about rebuilding from text.

Aditya: 

## V059 H05_Q27 AP8

**Point.** An environment detail beneath the libraries, such as the processor core count or how the operating system decodes a file format, can make a rerun fail even when every library version matches.

- H05_PaperB: In both examples where a lock-file rerun failed, the library versions matched and the difference came from elsewhere.
- H05_PaperB: The processor core count and the decoding of an image file format both sit below the libraries.

Claude (sample only): 

Aditya: 

## V060 H05_Q28 AP3

**Point.** The checklist used in the study was not built to separate parameter items from software versions.

- H05_PaperC: the checklist was not built to separate parameter reporting from software versions

Claude (sample only): 

Aditya: 

## V061 H06_Q01 AP1

**Point.** Direct uptake cites the original paper, whereas mediated uptake cites a review or textbook written after the paper.

- H06_PaperA: first edit within twelve months that cites the original paper
- H06_PaperA: first edit, at any time, citing a review or textbook written after the paper

Claude (sample only): 

Aditya: 

## V062 H06_Q01 AP2 (sample)

**Point.** Direct uptake must occur within twelve months of the paper's appearance, whereas mediated uptake is not restricted in time and can occur long after the paper appeared.

- H06_PaperA: first edit within twelve months that cites the original paper
- H06_PaperA: first edit, at any time, citing a review or textbook written after the paper

Claude (sample only): pass

Aditya: 

## V063 H06_Q02 AP2

**Point.** Mediated uptake is the first edit, at any time, that cites a review or textbook written after the paper.

- H06_PaperA: It entered an article only after a review had summarized it, and the editor cited the review.
- (already gold) Mediated uptake cites a review or textbook written after the paper, at any time.

Claude (sample only): 

Aditya: 

## V064 H06_Q04 AP2 (sample)

**Point.** The edit logs were read over a five-year period.

- H06_PaperA: Each finding was followed through the revision history of every general reference article covering its topic over five years, and the first citing edit was coded by route.

Claude (sample only): pass

Aditya: 

## V065 H06_Q25 AP1

**Point.** Coverage studies should report revision lag by finding group rather than as a single pooled figure.

- H06_PaperB: The paper recommends that coverage studies report lag by finding group rather than as a single pooled figure.

Claude (sample only): 

Aditya: 

## V066 H06_Q25 AP1 (sample)

**Point.** Coverage studies should report revision lag by finding group rather than as a single pooled figure.

- H06_PaperB: Coverage studies that report lag by finding group would give a fuller picture than pooled figures

Claude (sample only): pass

Aditya: 

## V067 H07_Q01 AP2 (sample)

**Point.** A direct question is one whose answer lies one typed edge from a named entity.

- H07_PaperC: a direct question needs only a single edge from a named entity

Claude (sample only): pass

Aditya: 

## V068 H07_Q02 AP1

**Point.** Keyword search handles such questions poorly, because it returns abstracts that contain the query terms and does not show how one entity is linked to another through a third entity.

- H07_PaperA: receives ranked abstracts that contain them, with the terms highlighted.
- (already gold) It returns abstracts that contain the query terms, but it does not show which method, finding, author or concept is linked to another through a third entity.

Claude (sample only): 

Aditya: 

## V069 H07_Q03 AP1

**Point.** On indirect questions the graph browser gave 72.5% correct answers, against 37.5% with keyword search.

- H07_PaperA: | graph browser | 90.0 | -2.5 | 72.5 | +35.0 |
- H07_PaperA: | keyword search interface | 92.5 | – | 37.5 | – |

Claude (sample only): 

Aditya: 

## V070 H07_Q03 AP3

**Point.** The interface comparison therefore depends on the question type.

- H07_PaperA: The graph browser performed much better than keyword search on indirect literature questions in a controlled comparison, and it showed no clear advantage on direct questions.

Claude (sample only): 

Aditya: 

## V071 H07_Q07 AP2

**Point.** Keyword search returns ranked abstracts that contain the query terms, and it does not show how the entities are linked through a third entity.

- H07_PaperA: Keyword search is effective at finding documents that contain named terms, but it does not show how a method, finding, author or concept is linked to another through a third entity.
- (already gold) In the keyword search interface, a user enters query terms and receives ranked abstracts that contain them, with the terms highlighted.

Claude (sample only): 

Aditya: 

## V072 H07_Q08 AP2

**Point.** No estimate of how often these edges were correct was made.

- H07_PaperA: The findings rest on one corpus, on edges added without a precision check, and on small groups of participants.

Claude (sample only): 

Aditya: 

## V073 H07_Q11 AP1

**Point.** An applies edge links a method to a task or material that the sentence says the method was applied to.

- H07_PaperB: applies | method linked to a task or material named in the same sentence | the task must be one the method is applied to, not one only mentioned in background

Claude (sample only): 

Aditya: 

## V074 H07_Q11 AP3

**Point.** A concerns edge links a finding to a concept it is about, with no method as agent.

- H07_PaperB: concerns | finding linked to a concept it is about, with no method as agent | if a method is the agent the relation is reports instead

Claude (sample only): 

Aditya: 

## V075 H07_Q12 AP2 (sample)

**Point.** The rule-based extractor was least precise on reports, which was the lowest of its three precision values.

- H07_PaperB: The rule-based extractor was least precise on reports

Claude (sample only): pass

Aditya: 

## V076 H07_Q17 AP1 (sample)

**Point.** The study sampled 540 annotated triples, 60 for each extractor and relation type.

- H07_PaperB: We sampled 540 triples from a corpus of 1,140 abstracts on crop disease, and three trained annotators judged each one.
- H07_PaperB: Each figure rests on 60 triples from one corpus, so the figures indicate the scale of errors rather than exact rates.

Claude (sample only): pass

Aditya: 

## V077 H07_Q18 AP1

**Point.** The later paper reports that the earlier browsing study's graph browser answered indirect questions correctly in 72.5 % of cases, against 37.5 % with keyword search, which matches the earlier study's own indirect-question results.

- (already gold) It reported that its graph browser gave correct answers to indirect questions in 72.5 % of cases, against 37.5 % with keyword search.
- H07_PaperA: keyword search interface | 92.5 | – | 37.5 | –
- H07_PaperA: graph browser | 90.0 | -2.5 | 72.5 | +35.0

Claude (sample only): 

Aditya: 

## V078 H07_Q27 AP1

**Point.** The earlier graph used its relation labels without criteria for when an edge applies, so the precision of each label was not known.

- H07_PaperB: The relation labels of one earlier graph were used without criteria for when an edge applies, so the precision of each label has not been known.

Claude (sample only): 

Aditya: 

## V079 H08_Q06 AP1 (sample)

**Point.** Whether a result inspires may depend on the user's readiness to accept a return that changes the problem.

- H08_PaperA: We suggested that whether a result inspires depends on the user's readiness to accept a change of problem, and we recommended that evaluations record the user's goal state.

Claude (sample only): pass

Aditya: 

## V080 H08_Q08 AP1

**Point.** The findings describe the designers and engineers who took part, not searchers in general.

- H08_PaperA: We report a diary study in which designers and engineers logged their own searches over two weeks
- (already gold) They describe these groups and not searchers in general.

Claude (sample only): 

Aditya: 

## V081 H08_Q10 AP2

**Point.** The inspiration pass asks whether the result would change how the rater approaches the query, on a 0 to 3 scale.

- H08_PaperB: Inspiration pass | Would this result change how you approach the query? | 0 to 3

Claude (sample only): 

Aditya: 

## V082 H08_Q11 AP2

**Point.** Each engine returned twenty results for each query, and every result was judged.

- H08_PaperB: Each result was judged by three of thirty raters in a factual pass and an inspiration pass one week apart, with results blinded.
- (already gold) Each query was run on two engines, and each engine returned twenty results per query.

Claude (sample only): 

Aditya: 

## V083 H08_Q19 AP1 (sample)

**Point.** The earlier judging study proposed that an engine scoring higher on inspiration value should draw users into more exploratory engagement.

- H08_PaperC: If a page scores higher on inspiration value, it should also lead users to explore more, that is, to look past the first screen of results and follow what they find there.
- H08_PaperC: An earlier study of judging inspiration stated this expectation explicitly, but treated it as a reasonable expectation rather than a result, because its design did not observe engagement in real sessions.

Claude (sample only): pass

Aditya: 

## V084 H08_Q21 AP1

**Point.** Each participant was assigned at random to one engine's result page for one search, and each participant completed one session.

- H08_PaperC: 800 participants each completed one session on one of two engines
- (already gold) Each participant was assigned at random to one engine's result page for one search, and each search came from one of two query families.

Claude (sample only): 

Aditya: 

## V085 H08_Q21 AP1 (sample)

**Point.** Each participant was assigned at random to one engine's result page for one search, and each participant completed one session.

- H08_PaperC: each participant assigned at random to one engine's result page for one search
- (already gold) Eight hundred participants each completed one session.

Claude (sample only): pass

Aditya: 

## V086 H09_Q02 AP1

**Point.** Producers, readers, indexers and third parties each have their own interest in how indexing affects them.

- H09_PaperC: Producers, who create and host pages, have an interest in how their work is reused.
- H09_PaperC: Readers gain access to material they might not otherwise find.
- H09_PaperC: Indexers need to build a useful collection at all.
- H09_PaperC: Third parties, such as people who appear in pages, may also gain or lose something.

Claude (sample only): 

Aditya: 

## V087 H09_Q03 AP1 (sample)

**Point.** A blanket refusal asks that a whole site be skipped.

- H09_PaperA: asks that all of a site be skipped

Claude (sample only): pass

Aditya: 

## V088 H09_Q03 AP3

**Point.** A purpose-scoped refusal allows collection for some uses while refusing others.

- H09_PaperA: allows collection for some uses and refuses others

Claude (sample only): 

Aditya: 

## V089 H09_Q03 AP1 (sample)

**Point.** A blanket refusal asks that a whole site be skipped.

- H09_PaperB: The earlier study reports that a blanket refusal asks that a whole site be skipped

Claude (sample only): pass

Aditya: 

## V090 H09_Q03 AP3

**Point.** A purpose-scoped refusal allows collection for some uses while refusing others.

- H09_PaperB: a purpose-scoped refusal allows collection for some uses while refusing others

Claude (sample only): 

Aditya: 

## V091 H09_Q04 AP2

**Point.** The coders' codes were then reconciled.

- H09_PaperA: We apply the scheme to a corpus of sixty policy files from English-language sites, coded by two coders working separately and then reconciled.

Claude (sample only): 

Aditya: 

## V092 H09_Q06 AP2

**Point.** Such a signal would be classified as a purpose-scoped refusal, a category that allows collection for some uses while refusing others.

- H09_PaperA: | Purpose-scoped refusal | allows collection for some uses and refuses others | headlines allowed, full article text refused |

Claude (sample only): 

Aditya: 

## V093 H09_Q06 AP2 (sample)

**Point.** Such a signal would be classified as a purpose-scoped refusal, a category that allows collection for some uses while refusing others.

- H09_PaperB: The earlier study reports that a blanket refusal asks that a whole site be skipped, and that a purpose-scoped refusal allows collection for some uses while refusing others.
- (already gold) Its policy file allowed its headlines to be collected and refused full article text.
- (already gold) The coders placed this file in the purpose-scoped category.

Claude (sample only): pass

Aditya: 

## V094 H09_Q08 AP1

**Point.** Among the explicit opt-outs, blanket refusals outnumbered the other two categories.

- H09_PaperA: among the explicit opt-outs blanket refusals outnumbered the other two categories.

Claude (sample only): 

Aditya: 

## V095 H09_Q15 AP1

**Point.** One explanation is that small-site operators seldom use opt-outs mainly because they cannot identify the crawlers they would need to address.

- H09_PaperB: The interviews support a reading in which small-site operators seldom use opt-outs mainly because they cannot identify the crawlers they would address, while leaving open the alternative that they are indifferent to indexing.

Claude (sample only): 

Aditya: 

## V096 H09_Q20 AP1

**Point.** Small sites published machine-readable opt-outs less often than large sites in all three language groups.

- H09_PaperC: Small sites published machine-readable opt-outs less often than large sites in each language group, which supports the pattern.

Claude (sample only): 

Aditya: 

## V097 H09_Q20 AP1

**Point.** Small sites published machine-readable opt-outs less often than large sites in all three language groups.

- H09_PaperC: The small-sites row is the lowest of the three rows in each context, and the large-sites row is the highest.

Claude (sample only): 

Aditya: 

## V098 H09_Q23 AP1

**Point.** The audit samples public sites from three language groups, with small and large sites split evenly within each group.

- H09_PaperC: We audited 900 public sites, split evenly between small and large sites within three language groups, and read each site's public robots and policy files for machine-readable opt-outs.

Claude (sample only): 

Aditya: 

## V099 H09_Q26 AP1

**Point.** The interview study reads small-site operators' rare use of opt-outs as mainly due to their inability to identify the crawlers they would need to address.

- H09_PaperB: We read this as suggesting that small-site operators seldom use opt-outs mainly because they cannot identify the crawlers they would need to address, although the interviews cannot exclude indifference to indexing as an alternative.

Claude (sample only): 

Aditya: 

## V100 H10_Q01 AP2

**Point.** Citation faithfulness means that a cited passage, read alone, contains the claim attached to it.

- H10_PaperA: whether each cited passage, read alone, contains the claim it is attached to.

Claude (sample only): 

Aditya: 

## V101 H10_Q01 AP3

**Point.** The two properties can fail separately: an answer can be correct while its citations are unfaithful, and faithful citations can accompany an answer that omits a qualification.

- H10_PaperA: An answer can be right for reasons that the cited text does not show, and a cited text can be accurate while the answer built on it drops a condition.

Claude (sample only): 

Aditya: 

## V102 H10_Q09 AP1

**Point.** The comparison by question type was run on one document collection, the Valdor Municipal Reports corpus of municipal permit, fee and deadline reports.

- H10_PaperA: In an annotation study over one municipal report corpus, citation support varied by question type for two generators that received the same passages
- (already gold) The study used the Valdor Municipal Reports corpus, a set of municipal permit, fee and deadline reports split into passages of about one paragraph.

Claude (sample only): 

Aditya: 

## V103 H10_Q09 AP2

**Point.** The two generator systems compared were a single-pass generator and an iterative generator that drafts an answer, rereads the passages and revises it.

- H10_PaperA: for answers from two generator systems that share the same retrieved passages.
- (already gold) The single-pass generator writes its answer in one pass from the top three passages, attaching each citation to a claim.
- (already gold) The iterative generator drafts an answer, rereads the passages, and revises the answer before output.

Claude (sample only): 

Aditya: 

## V104 H10_Q10 AP1

**Point.** A conclusion is jointly supported when no single cited passage contains it but the cited passages together entail it.

- H10_PaperB: This paper defines joint support for conclusions that several passages together entail
- H10_PaperB: Such a check cannot credit an answer whose conclusion no single passage states.

Claude (sample only): 

Aditya: 

## V105 H10_Q11 AP1 (sample)

**Point.** A correct answer whose conclusion needs two cited passages can be marked partly unsupported when each citation is checked alone, because neither passage states the conclusion.

- H10_PaperB: Under joint support, it finds none in any single passage, and the answer appears unsupported even when it is correct.

Claude (sample only): pass

Aditya: 

## V106 H10_Q11 AP2 (sample)

**Point.** On the authors' constructed two-source answers, per-citation judging accepted 38% as fully supported, against 79% under joint judging.

- H10_PaperB: Read down the per-citation row, the share falls from 38 % for two-source conclusions to 21 % for three-source ones
- H10_PaperB: Read down the joint row, the share falls only slightly, from 79 % to 70 %.
- (already gold) The authors constructed 90 answers from this corpus, 60 with two-source conclusions and 30 with three-source conclusions.

Claude (sample only): pass

Aditya: 

## V107 H10_Q11 AP2 (sample)

**Point.** On the authors' constructed two-source answers, per-citation judging accepted 38% as fully supported, against 79% under joint judging.

- H10_PaperC: reported that joint judging accepted far more two-source answers than per-citation judging on its own corpus.
- (already gold) For two-source conclusions, joint judging accepted 79 % of answers as fully supported, against 38 % under per-citation judging.

Claude (sample only): pass

Aditya: 

## V108 H10_Q11 AP3

**Point.** How often this happens in deployed systems has not been measured, because the figures describe controlled answers rather than deployed systems.

- H10_PaperB: The annotation study does not settle this question for deployed systems, but it gives a controlled measure of the gap on constructed answers.

Claude (sample only): 

Aditya: 

## V109 H10_Q11 AP3

**Point.** How often this happens in deployed systems has not been measured, because the figures describe controlled answers rather than deployed systems.

- H10_PaperB: The construction of the answers limits how far these results carry to deployed systems, and whether correct answers are routinely rejected in practice remains an open question for future work.

Claude (sample only): 

Aditya: 

## V110 H10_Q13 AP2

**Point.** The gap between per-citation and joint judging is larger for three-source conclusions than for two-source conclusions.

- H10_PaperB: the gain was larger for three-source conclusions

Claude (sample only): 

Aditya: 

## V111 H10_Q14 AP2

**Point.** A single passage that itself contains the conclusion is credited by a per-citation check, because that check asks whether each citation, read alone, contains the claim.

- H10_PaperA: Citation faithfulness means that a cited passage, read alone, contains the claim attached to it.

Claude (sample only): 

Aditya: 

## V112 H10_Q17 AP1

**Point.** Evaluators of answers whose conclusions combine several passages should judge the cited set jointly rather than each citation alone, and the paper recommends this.

- H10_PaperB: we argue that evaluators should judge the cited set jointly.

Claude (sample only): 

Aditya: 

## V113 H10_Q17 AP2

**Point.** Per-citation judging underestimates answers whose conclusions are established only by several passages together.

- H10_PaperB: so answers that need more passages are judged less supported when each citation is checked alone.
- (already gold) In the annotation study, joint judging accepted substantially more answers than per-citation judging, and the difference was greater for conclusions that needed three sources.

Claude (sample only): 

Aditya: 

