# Webis corpus: what it gives + uses (Fable helper, 7 Dec 2026; pypdf on all 100, 8 read closely)
Headings good (97/100 "1 Introduction"); table captions 87/100, 3-6 tables/paper; table bodies medium (flattened headers);
RQs sparse (20/100, explicit RQ1 in ~4); contributions 41; references parse in 71 (median ~30); vocab: TREC 51, BM25 43, MS MARCO 34, nDCG@10 29...
Number ranges rough (BM25 TREC DL nDCG@10 0.48-0.49, rerankers 0.62-0.80).
Only ~1/3 are "method beats baselines" papers; rest test collections, user/crowd studies, shared tasks, NLP.
Uses: 1 vocab + range sheet (fact table); 2 paper-type blueprints (4-5 types) from headings+captions; 3 realism counts ours vs 100;
4 real reference pool (71 clean lists; medium risk); 5 reverse-engineered skeletons with facts: skip (memory leak, extraction errors).
Recommend 1+2+3, add 4 if papers look bare. Extracted texts: scratchpad/txt/, script scratchpad/scripts/ext.py.
