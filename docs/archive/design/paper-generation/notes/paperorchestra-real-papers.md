# How PaperOrchestra uses real papers (Fable helper, 7 Dec 2026; arXiv 2604.05018v1 + vendored code)
1 PaperWritingBench: 200 papers (100 CVPR25, 100 ICLR25). MinerU PDF->Markdown; PDFFigures 2.0 figures/tables.
  LLM (Gemini-3.1-Pro) reverse-engineers: idea sparse (~590 w), idea dense (~1,070 w), experimental log (~1,530-2,390 w; every table number, figures as "Observation:").
  Template/guidelines = official venue files. Dropped: title, authors, citations, narrative; refs kept as hidden gold.
  Leak control: anonymising, universal anti-leakage prompt, search cutoff. No leak test reported.
2 Lit agent: plans macro (10-20) + micro (30-50) searches; Gemini Flash + Google Search; Semantic Scholar check (fuzzy title >70, +10 same year, abstract, before cutoff); writer must cite >=90% of verified refs; abstracts only.
3 Eval: Citation F1 with P0 must-cite / P1 good-to-cite (F1 27.8-29.9); lit review quality 0-100; simulated reviewers; SxS both orders, two LLM judges; 11 humans, 40 papers, 180 pairs.
4 Vendored copy: no dataset, no reverse-engineering code (prompts in paper App F.2), no ScholarPeer. autoraters/ present but unused. Lit step stubbed ("v2r" cites from supplied list). Markdown output, Claude/Qwen, anti-leakage prompt kept.
5 Copy: (a) real paper -> style/structure card (sections, table shapes, lengths, counts), not facts; (b) real reference lists as citation pool with P0/P1 + ID check; (c) real Webis papers as yardstick: SxS + lit-review quality vs originals.
Unverified: per-cell SxS rates, dataset release, any leak rate.
