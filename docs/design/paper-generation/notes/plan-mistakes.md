# Plan mistakes (Fable reviewer, 7 Dec 2026)
Certain:
1 Markers vs PaperOrchestra: PO has no marker code; reads literal values from experimental_log (paper_writer.py:98-104); outline is a model call with no bypass (paper_writer.py:111-112); writes whole paper per call. Fix: paper-builder paragraph loop owns writing.
2 Scorer has no "right papers cited" mark; effect verdict/best/trend not checked (thesis-scorer text.py:18-30). Fix: scorer phase.
3 Scoring uses LLM reader/judge, default orch-model = Qwen (text.py:9-17; backend/evqa/cli.py:202). Fix: Claude gateway + hand-label 40 answers.
4 No export step; pfbench makes its own questions and would overwrite gold (pfbench.py:1-13). Fix: export phase + not-reported gold.
5 One value per setting vs FlexRank example with 4 values on same setting. Fix: each study a named setting difference.
6 Circular gates: bar 5 needs phase 9; ranges before questions; phase 0 done-when mismatch.
7 Page says RAG check optional; plan says dropped.
8 Phase 0 hides work: pb uses anthropic/openai SDK vs pf claude CLI; 10 modules share names, diverged; no IR schema / test-collection facts; packs/genres deleted breaks packs.py render_template, write.py:28-30.
Likely:
9 Hand-check bar 48/50 vs pb's 94% (~47/50). Fix: check all question-evidence facts, sample background.
10 Unplanned text unchecked (1,607 statements). Fix: no-digits rule (pb checkstep.py:458) + name co-occurrence search.
11 Real baseline values (BM25 0.506) leak. Fix: draw inside range.
12 No dev/test split or freeze; realism compares pypdf text vs Markdown.
