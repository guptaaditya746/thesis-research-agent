"""Curated evidence bundles: hand-chosen original passages per fresh question, as evqa FindHit objects.

    from bundles import curated_hits
    hits = curated_hits("e1")          # list[FindHit]; every passage is paper[start:end] exactly

A passage is picked by the start offset of one of evqa's own passages (evqa.find.passages.divide, which joins a
table to its bold caption), so the unit is the same as in Find's output. Role "value" = states values of the
measure (tables, result sentences); "context" = states a setting for the paper's values (setup, method). Chosen
by hand from the paper text before any run; no gold text enters a passage (only source text and offsets).
"""
from __future__ import annotations

from evqa import corpus
from evqa.contracts import FindHit, Passage
from evqa.find.passages import divide

# qid -> paper -> [(passage start offset, role, why)]
BUNDLES: dict[str, dict[str, list[tuple[int, str, str]]]] = {
    "e1": {
        "P15": [(12213, "context", "defines the default and tuned settings"),
                (14464, "value", "Table 2 with caption: the tuned and default HarborQA columns"),
                (17005, "value", "text on the tuned HarborQA column")],
        "P16": [(7420, "context", "systems run as published, not re-tuned on HarborQA"),
                (14472, "value", "Table 2 with caption: LanternDense at depth 100 (a conflicting value)"),
                (4163, "value", "related-work sentence citing 0.413 at depth 1000 (a conflicting value)")],
    },
    "e2": {
        "P1": [(9105, "context", "training subsets of 1000-50000 questions"),
               (10074, "context", "defines the three measures incl. P@10"),
               (17969, "value", "text on Table 4 (P@10 pattern)"),
               (18880, "value", "Table 4 with caption: P@10 on HarborQA per training size"),
               (14765, "value", "Table 2 with caption: nDCG@10 per training size (other measure)")],
    },
    "e3": {
        "P15": [(12213, "context", "defines the default and tuned settings"),
                (11770, "context", "depth 1000 for every run"),
                (14464, "value", "Table 2 with caption"),
                (16539, "value", "text on the default HarborQA column")],
        "P16": [(7420, "context", "systems run as published, not re-tuned on HarborQA"),
                (14472, "value", "Table 2 with caption: LanternDense at depth 100 (another LanternDense value)")],
    },
    "e4": {
        "P15": [(9657, "context", "claims each system is scored on both collections"),
                (14464, "value", "Table 2 with caption: FenwickNews columns"),
                (17635, "value", "text: AshlarRank, ForgeT5 and QuillDense each appear in a single cell")],
        "P1": [(10715, "context", "the three compared systems"),
               (14765, "value", "Table 2 with caption: nDCG@10 on FenwickNews and HarborQA"),
               (17654, "value", "Table 3 with caption: MRR@10, ForgeT5 on FenwickNews (other measure)"),
               (19185, "context", "FenwickNews appears only in Tables 2 and 3")],
    },
    "e5": {
        "P19": [(10432, "context", "compared systems: BM25, Marlow-run1, Marlow-run2"),
                (16105, "context", "results intro: three systems on ArgSift-2026"),
                (16649, "value", "Table 2 with caption: Marlow-run2 0.562, no phase")],
        "P20": [(1766, "context", "team Tidewater Search Lab, best run marlow-bestrun-1"),
                (4747, "context", "results reported for a pilot and a final phase"),
                (12488, "value", "Table 2 with caption: marlow-bestrun-1 (phase pilot)")],
    },
}


def curated_hits(qid: str, texts: dict[str, str] | None = None) -> list[FindHit]:
    texts = texts if texts is not None else corpus.papers("webis")
    out = []
    for paper, picks in BUNDLES[qid].items():
        text = texts[paper]
        by_start = {p.start: p for p in divide(text)}
        passages = []
        for start, role, _why in picks:
            p = by_start.get(start)
            if p is None:
                raise ValueError(f"{qid} {paper}: no passage starts at {start}")
            assert text[p.start:p.end] == p.text
            passages.append(p.model_copy(update={"role": role}))
        passages.sort(key=lambda p: p.start)          # document order, as Find gives them
        out.append(FindHit(paper=paper, sources=[], screen="yes", screen_reason="curated bundle (hand-picked)",
                           passages=passages, details={"curated": True}))
    return out


if __name__ == "__main__":
    for q in BUNDLES:
        for h in curated_hits(q):
            for p in h.passages:
                print(q, h.paper, p.start, p.end, p.kind, p.role, repr(p.text[:80]))
