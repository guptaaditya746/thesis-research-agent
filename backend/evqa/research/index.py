"""Word search over the objects of the corpus: BM25 ranking and exact-text lookup. No vectors, no learned parts.

    ix = Index(docs)
    ix.search("re-ranking latency per query", paper=None, kind=None, k=8)   -> [Hit]
    ix.find("Orvel-large")                                                  -> {paper: [object ids]}
    ix.titled(question)                                                     -> papers whose title stands in the text

One unit per paragraph, table (caption, header names, every text cell, group names, notes) and figure (caption).
A hit names an addressable object; what the model then reads is the object itself, not the hit.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from evqa.research.structure import Doc, Figure, Para, Table

TOKEN = re.compile(r"[a-z0-9]+(?:[@+][a-z0-9]+)*")
K1, B = 1.2, 0.75


def words(text: str) -> list[str]:
    out = []
    for tok in TOKEN.findall(text.lower()):
        out.append(tok)
        if "@" in tok or "+" in tok:
            out += [p for p in re.split(r"[@+]", tok) if p]
        elif len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
            out.append(tok[:-1])
    return out


def table_text(t: Table) -> str:
    parts = [t.caption, " ".join(" ".join(h) for h in t.header), " ".join(n.text for n in t.notes)]
    seen: set[str] = set()
    for r in t.rows:
        for x in [r.group, *r.texts()]:
            if x and x not in seen:
                seen.add(x)
                parts.append(x)
    return " \n".join(parts)


@dataclass
class Hit:
    id: str
    paper: str
    kind: str
    score: float
    matched: list[str]


class Index:
    def __init__(self, docs: dict[str, Doc]) -> None:
        self.docs = docs
        self.units: list[tuple[str, str, str, Counter, int]] = []        # id, paper, kind, word counts, length
        self.texts: dict[str, str] = {}
        df: Counter = Counter()
        for pid, doc in docs.items():
            for oid in doc.order:
                o = doc.objects[oid]
                if isinstance(o, Table):
                    txt, kind = table_text(o), "table"
                elif isinstance(o, Figure):
                    txt, kind = o.caption, "figure"
                elif isinstance(o, Para):
                    txt, kind = o.text, "text"
                else:
                    continue
                ws = Counter(words(txt))
                self.units.append((oid, pid, kind, ws, sum(ws.values())))
                self.texts[oid] = txt
                df.update(ws.keys())
        self.n = len(self.units)
        self.avg = sum(u[4] for u in self.units) / max(1, self.n)
        self.idf = {w: math.log(1 + (self.n - d + 0.5) / (d + 0.5)) for w, d in df.items()}

    def search(self, query: str, paper: str | list[str] | None = None, kind: str | None = None, k: int = 8) -> list[Hit]:
        q = list(dict.fromkeys(words(query)))
        papers = {paper} if isinstance(paper, str) else set(paper) if paper else None
        hits = []
        for oid, pid, knd, ws, n in self.units:
            if (papers and pid not in papers) or (kind and knd != kind):
                continue
            score, matched = 0.0, []
            for w in q:
                f = ws.get(w, 0)
                if f:
                    score += self.idf[w] * f * (K1 + 1) / (f + K1 * (1 - B + B * n / self.avg))
                    matched.append(w)
            if score > 0:
                hits.append(Hit(oid, pid, knd, score, matched))
        hits.sort(key=lambda h_: -h_.score)
        return hits[:k]

    def find(self, text: str, paper: str | list[str] | None = None) -> dict[str, list[str]]:
        """Objects that hold the exact text (letter case ignored), per paper, in reading order."""
        needle = text.lower().strip()
        papers = {paper} if isinstance(paper, str) else set(paper) if paper else None
        out: dict[str, list[str]] = {}
        if not needle:
            return out
        for oid, pid, _k, _ws, _n in self.units:
            if papers and pid not in papers:
                continue
            if needle in self.texts[oid].lower():
                out.setdefault(pid, []).append(oid)
        return out

    def titled(self, text: str) -> list[str]:
        low = text.lower()
        return [pid for pid, d in self.docs.items() if d.title and d.title.lower() in low]
