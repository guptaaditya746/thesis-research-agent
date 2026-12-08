"""The prototype's evidence tools over the fixed corpus, all code: search, open_context and the anchor checks of
submit_finding (the verifier call itself is in loop.py).

    corpus = Corpus.load("webis")
    hits = search(corpus, ["Corvan", "grain yield"])          # [{"ref", "section", "snippet"}]
    text, windows = open_context(corpus, "P2:7")               # passage + heading + neighbours, each "[ref] text"
    problems = check_finding(corpus, draft, checklist, opened) # {"value": "", "c1": "value is not copied ..."}

A reference is "<paper>:<passage index>" over find/passages.divide (a table keeps its caption). A quote is accepted
only inside the text open_context showed for the reference it cites (anchor tolerance: whitespace, dashes, quotes).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from evqa import corpus as corpus_mod
from evqa.contracts import Passage
from evqa.extract import anchor
from evqa.extract.cells import _words_in, within
from evqa.find.passages import divide
from evqa.find.search import find_term, rank_passages

SEARCH_K = 6
SNIPPET = 240
MAIN_CHARS = 2500
NEIGHBOUR_CHARS = 700
NUMBER = re.compile(r"\d+(?:\.\d+)?")


@dataclass
class Corpus:
    texts: dict[str, str]
    passages: dict[str, list[Passage]]
    index: dict[str, anchor.Index] = field(default_factory=dict)

    @classmethod
    def load(cls, domain: str) -> Corpus:
        texts = corpus_mod.papers(domain)
        return cls(texts, {p: divide(t) for p, t in texts.items()})

    def idx(self, paper: str) -> anchor.Index:
        if paper not in self.index:
            self.index[paper] = anchor.Index(self.texts[paper])
        return self.index[paper]


def parse_ref(corpus: Corpus, ref: str) -> tuple[str, int] | None:
    m = re.fullmatch(r"\s*\[?([A-Za-z0-9_-]+):(\d+)\]?\s*", ref or "")
    if not m or m.group(1) not in corpus.passages or int(m.group(2)) >= len(corpus.passages[m.group(1)]):
        return None
    return m.group(1), int(m.group(2))


def search(corpus: Corpus, terms: list[str], k: int = SEARCH_K, max_terms: int = 4) -> list[dict[str, str]]:
    """Passages holding the most of `terms` (exact whole words, find/search.py), best first, with a snippet around
    the first match. The agent may give 4 terms; the fixed variant passes up to 8 single words."""
    terms = [t for t in (str(t).strip() for t in terms) if t][:max_terms]
    if not terms:
        return []
    out = []
    for r, n in rank_passages(corpus.passages, terms, k):
        p = corpus.passages[r.paper][r.index]
        at = min((s for t in terms for s, _ in find_term(t, p.text)), default=0)
        a = max(0, at - SNIPPET // 2)
        out.append({"ref": f"{r.paper}:{r.index}", "section": p.section, "terms_matched": str(n),
                    "snippet": " ".join(p.text[a:a + SNIPPET].split())})
    return out


def open_context(corpus: Corpus, ref: str) -> tuple[str, list[tuple[int, int]]]:
    """The passage with its heading and the passages before and after it, each block as "[ref] text", and the
    character windows of paper.md shown (quotes must lie inside them)."""
    got = parse_ref(corpus, ref)
    if got is None:
        return f"unknown reference {ref!r}", []
    paper, i = got
    ps = corpus.passages[paper]
    blocks, windows = [f"(paper {paper}, section: {ps[i].section or 'none'})"], []
    for j in (i - 1, i, i + 1):
        if 0 <= j < len(ps):
            p = ps[j]
            cap = MAIN_CHARS if j == i else NEIGHBOUR_CHARS
            shown = p.text[:cap]
            blocks.append(f"[{paper}:{j}] {shown}")
            windows.append((p.start, p.start + len(shown)))
    return "\n\n".join(blocks), windows


def _anchored(corpus: Corpus, paper: str, quote: str, windows: list[tuple[int, int]]) -> bool:
    return any(any(a <= s and e <= b for a, b in windows) for s, e in anchor.spans(corpus.idx(paper), quote))


def check_finding(corpus: Corpus, draft: dict, condition_ids: list[str],
                  opened: dict[str, list[tuple[int, int]]]) -> dict[str, str]:
    """Code checks per part ("" = passed): the reference was opened, the quote is inside the text shown for it, the
    value (every number of it) is in its quote, a condition's value is made of its quote's words."""
    out: dict[str, str] = {}
    got = parse_ref(corpus, draft.get("value_ref", ""))
    paper = got[0] if got else ""
    value, quote = str(draft.get("value", "")).strip(), str(draft.get("value_quote", "")).strip()
    if got is None:
        out["value"] = "value_ref is not a known reference"
    elif draft["value_ref"].strip("[] ") not in opened:
        out["value"] = "value_ref was not opened"
    elif not NUMBER.search(value):
        out["value"] = "value has no number"
    elif not quote or not _anchored(corpus, paper, quote, opened[draft["value_ref"].strip("[] ")]):
        out["value"] = "value_quote is not in the text shown for value_ref"
    elif any(x not in quote.replace(",", "") for x in NUMBER.findall(value.replace(",", ""))):
        out["value"] = "the value's number is not in value_quote"
    else:
        out["value"] = ""
    for c in draft.get("conditions") or []:
        cid, cval, cq = str(c.get("id", "")), str(c.get("value", "")).strip(), str(c.get("quote", "")).strip()
        cref = str(c.get("ref", "")).strip("[] ")
        cgot = parse_ref(corpus, cref)
        if cid not in condition_ids:
            out[cid or "?"] = "unknown condition id"
        elif not cval:
            out[cid] = "empty value"
        elif cgot is None or cgot[0] != paper:
            out[cid] = "condition ref is not a passage of the value's paper"
        elif cref not in opened:
            out[cid] = "condition ref was not opened"
        elif not cq or not _anchored(corpus, paper, cq, opened[cref]):
            out[cid] = "quote is not in the text shown for its ref"
        elif not within(cval, cq) and not _words_in(cval, cq):
            out[cid] = "value is not copied from the quote"
        else:
            out[cid] = ""
    return out
