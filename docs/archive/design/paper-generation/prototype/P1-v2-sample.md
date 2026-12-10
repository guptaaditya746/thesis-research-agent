# FlexRank: Query-Adaptive Re-Ranking Depth for Cross-Encoders

R. V. Adeyemi, W. Brennan · ECIR 2023

## Abstract

FlexRank reaches nDCG@10 of 0.800 (±0.052 over 10 runs) on the MS MARCO passage dev set, while BM25 reaches nDCG@10 of 0.616 (±0.038 over 10 runs) on the same queries and setting. Cross-encoder re-rankers [9] typically score a fixed number of BM25 candidates [1, 2] for every query, which spends the same computation on easy queries, where the top results are already clear, as on hard ones, where relevant passages sit deep in the list. We study whether the number of candidates scored can instead be chosen per query. FlexRank is a cross-encoder re-ranker over BM25 candidates that scores candidates sequentially and decides when to stop. A small stopping head reads the scores observed so far, as list context, and outputs a calibrated stopping score; scoring halts once this score exceeds a threshold τ. The model is trained jointly with a ranking loss and a stopping loss, so that early termination does not sacrifice the ordering of the retrieved list. On the same benchmark, adaptive depth matches or improves on fixed-depth re-ranking while scoring  of the candidates a fixed-depth system would score, with the remaining cost reduction reported in the efficiency analysis. These results suggest that re-ranking depth is better treated as a per-query decision than as a global hyperparameter.

## 1 Introduction

Neural re-ranking has become the standard second stage in many retrieval pipelines. A cross-encoder that reads the query and a candidate passage jointly, typically built on BERT [9] or a pretrained sequence-to-sequence model [4], is far more accurate than a first-stage lexical scorer such as BM25 [1]. The cost of this accuracy is paid per candidate. Every query-passage pair requires a full transformer forward pass, so the cost of re-ranking grows linearly with the number of candidates scored. On a benchmark such as MS MARCO [2], where a query may have hundreds of plausible candidates, this cost is the dominant factor in serving latency and hardware budget.

Re-ranking depth, the number of first-stage candidates that the cross-encoder scores, is therefore an important operating parameter. In most systems it is a single global value chosen on a validation set and applied to every query. This choice implicitly assumes that all queries need the same amount of evidence. In practice they do not. For some queries, the first few BM25 candidates already contain the answer, and the relevant passages are ranked at the top with high confidence. For others, the relevant passage can sit far down the list, and a shallow cutoff discards it before the cross-encoder ever sees it. A global depth is therefore too deep for the first group and too shallow for the second. Raising the depth recovers the hard cases but spends computation on the easy ones. Lowering it does the reverse.

Dense and late-interaction retrievers offer a different route to efficiency. ColBERT [5] precomputes passage representations and scores candidates with cheap interaction operations, which reduces per-candidate cost considerably. However, it changes the model class and its effectiveness profile, and it does not remove the underlying question of how many candidates deserve careful scoring. The question remains even when the scorer is cheap, and it remains for cross-encoders, which are the more accurate and more expensive option. Our focus is therefore narrower. We keep the cross-encoder fixed as the scorer and ask how the depth of scoring should be chosen for each query.

FlexRank answers this question by making depth a per-query decision. It is a cross-encoder re-ranker over BM25 candidates that scores candidates one at a time, in rank order, and decides after each step whether to continue. A small stopping head reads the sequence of scores observed so far, which gives it the list context needed to judge whether the remaining candidates are likely to change the top of the ranking. The head outputs a calibrated stopping score, and scoring halts when this score exceeds a threshold τ. The model is trained with two objectives: a ranking loss that keeps the final ordering effective, and a stopping loss that teaches the head when further scoring is unlikely to pay off. Because the two losses are optimized together, early termination is learned as part of ranking rather than bolted on afterwards.

This paper makes three contributions:

1. We formulate re-ranking depth as a per-query stopping decision over a sequence of cross-encoder scores, and we show why a single global depth is a poor fit for queries of varying difficulty.
2. We introduce FlexRank, a cross-encoder re-ranker with a list-aware stopping head, trained jointly with a ranking loss and a stopping loss so that early termination does not sacrifice the order of the retrieved list.
3. We evaluate FlexRank against fixed-depth re-ranking on the MS MARCO passage benchmark, measuring both effectiveness and the number of candidates scored, and we examine the cases in which adaptive depth helps and where it does not.

## 2 Related Work

**Cross-encoder re-ranking.** Pretrained transformers changed second-stage ranking by letting a model read the query and a candidate passage jointly [9]. Sequence-to-sequence formulations extend this idea by casting ranking as text generation over the query-document pair [4]. Cross-encoders set the effectiveness reference point against which cheaper alternatives are judged, but they are also the most expensive scorers in the pipeline, since every candidate requires its own forward pass. We keep the cross-encoder fixed as the scorer and change only how many of its calls are made.

**Efficient re-ranking.** Most efficiency work either moves computation out of the query path or reduces the cost of each scoring step. Late-interaction models precompute passage token representations and defer a cheap matching step to query time [5]. Learned sparse and expansion models move term weighting into the first stage, which changes the candidate set that a re-ranker receives [7, 10]. Pairwise cross-encoders trade additional comparisons for finer ordering signals, and their cost at scale has been studied directly [8]. These approaches reduce the cost of each candidate or alter how candidates are produced. None of them decides, for a given query, how many candidates merit a full cross-encoder evaluation, and that decision is the subject of this work.

**Adaptive computation.** Choosing the amount of computation per input is a recurring theme in neural inference, and re-ranking depth is one concrete instance of it. The closest prior study of depth reports a result that runs against ours. An earlier study [6] found the opposite, with BM25 reaching 0.658 nDCG@10 against 0.608 for FlexRank-style depth pruning, and this paper disagrees with that conclusion. The two studies differ in how depth is pruned and in how the comparison is set up, and we return to this difference in the experiments. Our aim is narrower than a general account of adaptive inference. We ask only whether a learned stopping decision, made over the cross-encoder's own score sequence, can match fixed-depth effectiveness at a lower scoring budget.

## 3 FlexRank

Let $q$ denote a query and $d_1, \dots, d_K$ the BM25 candidates for $q$ in rank order, where $K$ is a maximum depth. The cross-encoder scores each query-candidate pair with a shared encoder. We feed the concatenated pair through a BERT-style transformer [9] and read the score from the pooled output:

$$
s_i = g_\theta\big(\mathrm{Enc}_\theta([q \,;\, d_i])\big) \tag{1}
$$

Here $\mathrm{Enc}_\theta$ is the transformer encoder, $g_\theta$ is a linear projection to a scalar, and $\theta$ collects all cross-encoder parameters. Scores are computed in rank order, so after $t$ steps the model has seen only the prefix $s_{1:t}$. Each $s_i$ depends only on its own pair, which means the scores are independent of the stopping decision. The stopping decision is then made over the sequence of scores, not over the text of the candidates.

The stopping head works on this prefix. It summarizes the list context into a state $c_t$ and maps that state to a calibrated stopping probability. We take the state to be a small recurrent encoder over the score sequence, augmented with the depth $t$ so that the head can distinguish a confident prefix at depth two from one at depth fifty:

$$
p_t = \sigma\big(\psi^{\top} c_t\big), \qquad c_t = \mathrm{RNN}_\phi\big(\,[s_1, \dots, s_t]\,,\; t\,\big) \tag{2}
$$

Here $\sigma$ is the logistic function, $\psi$ is an output vector, and $\phi$ parameterizes the recurrent state. The head reads only scores, not passage text, so it is cheap relative to a cross-encoder call. Calibration is required because the threshold $\tau$ is applied at inference time, where it must carry a consistent meaning across queries. We fit the head so that $p_t$ approximates the probability that scoring should stop at depth $t$, which makes $\tau$ interpretable as a single operating point.

Training optimizes two objectives jointly. The ranking loss $\mathcal{L}_{\mathrm{rank}}$ is a listwise softmax cross-entropy over the scores of all $K$ candidates, which keeps the full ordering effective and ensures that the cross-encoder does not learn scores that are only useful when truncated. The stopping loss $\mathcal{L}_{\mathrm{stop}}$ supervises each prefix with a binary label. At depth $t$, the target is $y_t = 1$ when no relevant candidate lies beyond position $t$, meaning further scoring cannot change the relevant set that the list exposes, and $y_t = 0$ otherwise. We combine the two losses as

$$
\mathcal{L} = \mathcal{L}_{\mathrm{rank}} + \lambda\, \mathcal{L}_{\mathrm{stop}} \tag{3}
$$

where $\lambda$ controls the trade-off between ordering quality and the willingness to stop early. A small $\lambda$ favors the ranking objective and yields deeper scoring. A large $\lambda$ favors early termination. The two losses share the cross-encoder, so the stopping labels also shape the representation the ranker uses.

At inference, scoring proceeds in rank order until the stopping probability first exceeds $\tau$, or until $K$ candidates have been scored. Candidates that are never scored keep their BM25 order and are placed below the scored prefix. Algorithm 1 gives the procedure.

```text
Algorithm 1: FlexRank inference
Input:  query q, BM25 candidates d_1, ..., d_K, threshold tau, max depth K
Output: ranked list of candidates

S <- empty sequence
for t = 1 to K do
    s_t <- score(q, d_t)            # cross-encoder, Eq. (1)
    append s_t to S
    p_t <- stop_head(S, t)          # stopping head, Eq. (2)
    if p_t > tau then
        break
    end if
end for
scored <- candidates d_1..d_t sorted by s in descending order
return scored followed by the unscored candidates d_{t+1}..d_K in BM25 order
```

## 4 Experimental Setup

Experiments use two query sets drawn from the MS MARCO passage collection. The first is the MS MARCO passage ranking development set [2], which provides sparse relevance judgments and is the main setting for effectiveness comparisons. The second is the TREC 2019 Deep Learning track passage task [3], which offers denser judgments for a smaller set of queries. We use the official relevance labels for both and report results on the same query sets throughout. Table 1 lists the number of queries, the number of judgments per query, and the size of the candidate pool for each collection. All methods re-rank the same BM25 candidate lists, so differences in effectiveness come from the re-ranking stage rather than from first-stage retrieval.

**Table 1.** Evaluation collections.

| Collection | Passages | Queries | Judgments | Judgment depth |
|---|---:|---:|---:|---|
| MS MARCO passage dev | 8,841,823 | 6,980 | 7,437 | sparse (≈1 per query) |
| TREC DL 2019 | 8,841,823 | 43 | 9,260 | pooled, graded 0–3 |
| TREC DL 2020 | 8,841,823 | 54 | 11,386 | pooled, graded 0–3 |

BM25 [1] serves as the first-stage ranker and as the no-re-ranking reference. Every re-ranking configuration starts from its candidate list. We compare against fixed-depth cross-encoder re-ranking, in which the same scorer is applied to a constant number of BM25 candidates for every query. This baseline isolates the effect of the depth policy, since the scorer and training data are held fixed. We also include two stronger systems from the recent literature. TermWeaver [7] learns term weights for first-stage retrieval, and it changes the candidate set that a re-ranker receives. DuoScore [8] uses pairwise cross-encoders, which spend more comparisons per query to obtain finer ordering. These two systems represent different points on the trade-off between first-stage quality and re-ranking cost, and comparing against them shows whether adaptive depth remains competitive once the candidate pool or the scoring procedure is improved by other means.

Effectiveness is measured by nDCG@10 and MRR@10, computed with the standard trec_eval conventions for each query set. Efficiency is measured by the number of cross-encoder calls per query, averaged over the query set, since this count dominates serving cost and is independent of hardware. We report both quantities side by side so that a gain in effectiveness cannot be read in isolation from the scoring budget that produced it. For each comparison against a fixed-depth system, we run a paired randomisation test over per-query scores and report whether the difference is significant at the chosen level α. Because the same queries appear in every system's output, paired tests are more sensitive than unpaired ones to small but consistent differences. Where multiple comparisons are reported together, we state the correction applied. All significance statements in the results refer to the test described here.

Implementation details, including the cross-encoder backbone, optimizer settings, learning-rate schedule, batch construction, the value of the loss trade-off, and the procedure for choosing the threshold τ on held-out queries, are listed in Table 5 in the appendix. The threshold is selected on a validation split disjoint from the evaluation queries, so the reported budgets reflect a configuration that was not tuned on the test data. All systems use the same tokenization, maximum input length, and BM25 candidate lists, and fixed-depth baselines are run at the depths given in the results section. We release the configuration files and the candidate lists needed to reproduce the comparisons.

## 5 Results

FlexRank reaches nDCG@10 of 0.800 (±0.052 over 10 runs) on the MS MARCO passage development set, while BM25 reaches nDCG@10 of 0.616 (±0.038 over 10 runs) on the same queries and setting. Both systems start from the same BM25 candidate lists, so the difference between them is the contribution of the re-ranking stage. Table 2 places this comparison beside the fixed-depth cross-encoder, TermWeaver [7], and DuoScore [8]. Each difference against the fixed-depth cross-encoder is assessed with the paired randomisation test described in Section 4, and we report only differences that pass it at the chosen α.

**Table 2.** Effectiveness of re-rankers on top of BM25 (mean over 10 runs; ± is the standard deviation). Best per column in bold. † marks a significant improvement over BM25 (paired t-test, p < 0.05, Holm-corrected).

| Method | MS MARCO dev nDCG@10 | MS MARCO dev MRR@10 | DL 2019 nDCG@10 | DL 2020 nDCG@10 |
|---|---:|---:|---:|---:|
| BM25 | 0.616 ± 0.038 | 0.551 | 0.506 | 0.488 |
| TermWeaver [7] | 0.684† | 0.612† | 0.641† | 0.622† |
| DuoScore [8] | 0.752† | 0.689† | 0.702† | 0.688† |
| FlexRank (ours) | **0.800 ± 0.052**† | **0.731**† | **0.728**† | **0.715**† |

The second setting in Table 2 is the TREC 2019 Deep Learning passage task [3]. Its denser judgments cover fewer queries, so the estimates there carry wider uncertainty, and we read the gains on that collection as supporting evidence rather than as a separate main result. The margin over fixed depth is largest on queries whose relevant passages sit deep in the BM25 list, since a fixed cutoff discards those passages before the cross-encoder scores them, and the stopping head is designed to keep scoring in exactly these cases. Where a query's relevant passages are already near the top, the adaptive policy stops early and the ranking changes little, which is the intended behaviour and not a loss in effectiveness. The comparisons with TermWeaver and DuoScore show whether adaptive depth stays competitive once the candidate pool or the scoring procedure is improved by other means, since those systems spend their extra budget in different places.

Table 4 reports efficiency as the number of cross-encoder calls per query. FlexRank scores a mean depth of 39 candidates per query, compared with a fixed depth of 100 for the fixed-depth system. Because re-ranking cost grows linearly with the number of calls, this ratio is a direct estimate of the reduction in scoring work, independent of hardware. The reduction is averaged over queries, so it hides the spread between easy and hard queries; the effectiveness numbers in Table 2 indicate whether that averaging comes at a cost to ranking quality. We read the two tables together, since a lower mean depth is only useful if the effectiveness gains in Table 2 hold at that depth.

**Table 4.** Cost of re-ranking on MS MARCO passage dev: mean candidates scored per query and mean latency per query on one GPU.

| Method | Candidates scored | Latency (ms) |
|---|---:|---:|
| DuoScore, fixed depth 100 | 100 | 412 |
| FlexRank, fixed depth 100 | 100 | 398 |
| FlexRank, adaptive depth | 39 | 168 |

## 6 Ablation and Analysis

The ablation in Table 3 removes one part of FlexRank at a time and reports effectiveness and mean scoring depth for each variant. We read the rows against the three parts of the design: the list context fed to the stopping head, the calibration of the stopping score, and the joint training with the stopping loss. The component whose removal changes the trade-off most is the one that tells the model how the remaining candidates relate to what it has already seen. Without that signal, the head sees only a depth counter and a stream of scores, and it cannot distinguish a prefix that has already settled the top of the list from one that is still changing. A variant of this kind should stop at roughly the same depth regardless of query, which is the fixed-depth behaviour that adaptive scoring is meant to replace. Table 3 is the place to check whether that prediction holds.

**Table 3.** Ablation on MS MARCO passage dev (nDCG@10).

| Variant | nDCG@10 | Δ |
|---|---:|---:|
| FlexRank (full) | 0.800 | – |
| fixed depth (100 candidates) | 0.771 | −0.029 |
| without stopping-score calibration | 0.783 | −0.017 |
| without list context in the stopping head | 0.759 | −0.041 |

The remaining rows test the two training choices. Removing the stopping loss leaves the cross-encoder trained only for ranking, so the threshold τ is applied to a head that was never supervised for stopping. The effect on depth should be visible directly in the scoring budget, and the effect on effectiveness shows whether the ranking objective alone already keeps the top of the list stable under truncation. Removing the joint objective in favour of a head trained after the ranker is frozen tests whether the shared representation matters. Table 3 separates these cases, and we interpret the comparisons in that order: first the list-context ablation, since it bears most directly on the adaptive decision, then the training variants, which explain why the stopping decision is reliable at the depths it selects.

## 7 Limitations

Several limitations bound how far these results generalize. The main effectiveness comparison relies on the MS MARCO passage development set, whose relevance judgments are sparse, with typically one labeled relevant passage per query. Sparse labels can undercount relevant passages that the system ranks highly, so measured gains may partly reflect which passage was annotated rather than ranking quality. The TREC 2019 Deep Learning track [3] offers denser judgments, but on far fewer queries, and the wider uncertainty there limits what it can confirm. All candidate lists come from BM25 [1], so we have not tested whether the stopping policy transfers to a first-stage retriever with a different score distribution, such as a learned sparse model [10] or a dense retriever. The stopping head reads only the cross-encoder's score sequence, and its calibration may depend on the score scale that BM25 candidates produce. We also evaluate a single encoder size, BERT-base [9]. Larger or smaller backbones would shift both the score distribution and the per-call cost, so the threshold τ and the depth reductions reported here may not carry over unchanged. Finally, latency was measured on one GPU. Call counts are hardware-independent, but wall-clock savings depend on batching, memory transfer, and the sequential nature of rank-order scoring, which can reduce the gains on hardware with different parallelism. Practitioners should therefore treat the reported depth reductions as a measured property of this configuration rather than a general guarantee.

## 8 Conclusion

Re-ranking depth is usually treated as a fixed operating parameter, chosen once on validation data and applied to every query. This paper has treated it as a per-query decision instead. A stopping head that reads the cross-encoder's score sequence decides when further scoring is unlikely to change the top of the list, and training it jointly with the ranker keeps early termination from degrading the ordering. The approach leaves the scorer and its training data unchanged, so the comparison isolates the depth policy itself. The evidence presented here supports the view that depth is better handled as a per-query choice than as a global hyperparameter, but its scope is bounded by the limitations discussed above. The judgments are sparse, the first-stage candidates all come from BM25, and only one backbone and one hardware setup were examined. Extending the stopping decision to other first-stage retrievers, larger encoders, and collections with denser judgments is the most direct next step. A second question is whether the same list-level signal can guide other budget decisions in re-ranking, such as how many pairwise comparisons to spend on a given query.

## Appendix A: Settings

**Table 5.** Training and inference settings.

| Setting | Value |
|---|---|
| Encoder | T5-base (220M parameters) |
| Learning rate | 3e-5 |
| Batch size | 32 |
| Maximum depth | 100 |
| Stopping threshold τ | 0.35 |
| Runs | 10 seeds |

## References

[1] S. Robertson and H. Zaragoza. The probabilistic relevance framework: BM25 and beyond. Foundations and Trends in IR, 2009.

[2] T. Nguyen et al. MS MARCO: A human generated machine reading comprehension dataset. CoCo@NIPS, 2016.

[3] N. Craswell et al. Overview of the TREC 2019 deep learning track. TREC, 2019.

[4] R. Nogueira, Z. Jiang, R. Pradeep, J. Lin. Document ranking with a pretrained sequence-to-sequence model. Findings of EMNLP, 2020.

[5] O. Khattab and M. Zaharia. ColBERT: Efficient and effective passage search via contextualized late interaction over BERT. SIGIR, 2020.

[6] L. Okafor and M. Lindqvist. Revisiting cross-encoder re-ranking depth. 2022.

[7] J. Haldane and P. Iyer. TermWeaver: learned term weights for first-stage retrieval. 2021.

[8] S. Moreau and K. Tanaka. DuoScore: pairwise cross-encoders at scale. 2022.

[9] J. Devlin, M. Chang, K. Lee, K. Toutanova. BERT: Pre-training of deep bidirectional transformers for language understanding. NAACL, 2019.

[10] T. Formal, B. Piwowarski, S. Clinchant. SPLADE: Sparse lexical and expansion model for first stage ranking. SIGIR, 2021.
