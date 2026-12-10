"""evqa research agent (8 Dec 2026): structure -> tools -> investigation -> evidence execution.

Opt-in and isolated: `evqa run` and `evqa.compiler` are unchanged and stay as comparison arms.

    structure.py   paper.md -> addressable objects with exact places (code only, no meaning)
    index.py       word search over those objects (BM25 and exact text; no vectors)
    tools.py       the toolkit an investigating model uses: search, find, outline, read, raw
    execute.py     operations over pointed-at values with obligations checked by code
    agent.py       the bounded investigation loop and its state
"""
