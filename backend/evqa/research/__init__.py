"""System N (redesign of 10 Dec 2026): index-free, evidence-traceable investigation with optional frozen protocols.

Design: docs/system-n-redesign.md. The original System N (BM25 index, cell-reference compute) is in git 8d30b50cd.

    corpus.py         a folder of documents, read-only: ids, aliases, hashes, line/char maps; lazy structure
    structure.py      paper.md -> sections, paragraphs, tables with exact char offsets (outline, table extents)
    search.py         on-demand ripgrep (literal, regex) and RapidFuzz (fuzzy) search; no stored index
    ledger.py         exposure ledger: every span shown to the model (E#) and every calculation (D#)
    tools.py          list_documents, outline, search, read, calculate, answer validation
    protocol.py       protocol drafting (no corpus access), researcher dialogue, freezing
    engine.py         the shared loop for autonomous and protocol-guided runs; budgets; termination
    prompts.py        turn prompt with the exploration skill; protocol author prompts
    record.py         eval-record-v1 and the thesis-scorer view
"""
