"""List the blank-line paragraphs of a paper with offsets (helper for choosing curated spans by hand).

    uv run python ../experiments/evidence-bundles/paras.py P15 [grep-word]
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def paragraphs(text: str):
    for m in re.finditer(r"(?:[^\n]+\n?)+", text):
        s, e = m.start(), m.end()
        while e > s and text[e - 1] == "\n":
            e -= 1
        yield s, e, text[s:e]


if __name__ == "__main__":
    paper = sys.argv[1]
    text = (REPO / "data/dataset/webis" / paper / "paper.md").read_text(encoding="utf-8")
    word = sys.argv[2].lower() if len(sys.argv) > 2 else None
    for i, (s, e, t) in enumerate(paragraphs(text)):
        if word and word not in t.lower():
            continue
        print(f"[{i}] {s}-{e}: {t[:400]!r}\n")
