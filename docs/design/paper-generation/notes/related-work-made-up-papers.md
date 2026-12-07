# Related work: generated papers/documents with controlled content (Fable helper, 7 Dec 2026)
arXiv ids checked against the arXiv API; "how content is controlled" partly from summaries (unchecked detail marked).

## Closest to us
- RAGEval / DRAGONBall (2408.01262): schema -> config -> document -> QA (finance/law/medical). We: Q&A first, papers, code-planted positions.
- RIKER (2601.08847): truth first, docs after, deterministic scoring; docs reportedly template-based (2603.08274).
- PhantomWiki (2502.20377): made-up universe, wiki pages, answers by construction.
- Summary of a Haystack (2407.01370): planted insights across docs; coverage + citation scores.
- FLAWS (2511.21843), LegalWiz/ContraGen (2510.03418): planted errors/contradictions, localization.

## Others
PaperOrchestra 2604.05018 (our writer); InfiniteScienceGym 2604.13201; Contradiction detection in RAG 2504.00180; ContraDoc 2311.09182;
LimitGen 2507.02694; RepLiQA 2406.11811; FictionalQA 2506.05639; AI Scientist 2408.06292 / v2 2504.08066; data-to-paper 2404.17605;
Agent Laboratory 2501.04227; CycleResearcher 2411.00816; AutoSurvey 2406.10252; STORM 2402.14207; BadScientist 2510.18003;
IDMGSP aclanthology.org/2023.trustnlp-1.17.
Lower: Loong 2406.17419, FRAMES 2409.12941, NeedleBench 2407.11963, BABILong 2406.10149, Michelangelo 2409.12640, ConflictBank 2408.12076,
ClashEval 2404.10198, FaithEval 2410.03727, Fakepedia 2312.02073, TOFU 2401.06121, RGB 2309.01431, MultiHop-RAG 2401.15391,
DataMorgana 2501.12789, SciFact claim gen 2203.12990, ReviewerGPT 2306.00622, SPOT 2505.11855, 2509.08713, LIT-RAGBench 2603.06198.
UNVERIFIED (don't cite): 2611.12820, 2606.19749, 2610.11087, 2605.17301, aclanthology.org/2026.lrec-1.589.

## Gap
No work found that writes full publication-like papers around preset QA gold with tracked fact positions (short search, not systematic).

## Ideas to borrow
- Coverage and citation as separate scores (Summary of a Haystack).
- Completeness / hallucination / irrelevance metrics (RAGEval; check names).
- Regenerable corpora from a seed against data leaks (RIKER, PhantomWiki).
- Contradiction types: self, pair, conditional 3-doc (2504.00180); six types (LegalWiz).
- Read-back check that planted items are valid (FLAWS).
- Fictional entities + unanswerable questions (FictionalQA, RepLiQA, InfiniteScienceGym).
- Realism: detector accuracy (IDMGSP), LLM-reviewer acceptance (BadScientist), win rate vs real papers (PaperOrchestra eval).
- Number-to-source tracing (data-to-paper).
