"""Find source regions for a Spec, all code: weighted word overlap between each need and each region.

    index = Index(docs)
    index.rank(spec, exclude=set(), items=None)[:5]        # [(region id, score)], best first
    index.covering(spec)                                    # the regions an absence claim would have to inspect

A region's words are its own text (a table: caption, headers, row labels and its text cells; a paragraph: its
sentences). A word counts by how rare it is over all regions (log inverse region frequency), so "the" or a measure
every table reports weighs little and a system name weighs much. No word list is hard-coded.

`rank` scores a region by how many needs it speaks to: per need, the weight of its matched words over the weight of
all its words; the sum over needs, plus the best-matched option. `items` restricts the scoring to some needs or
options: this is how an unresolved obligation ("no value for option o2") drives the next search.

`covering` is the scope of an absence claim: the regions with numbers that hold a key word of the measure need and of
every thing need. It is a word test, so a paraphrase can escape it; the answer says which words were used.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from evqa.compiler.source import Doc, Region, Table
from evqa.compiler.spec import Need, Spec

_WORD = re.compile(r"[a-z0-9]+(?:@[0-9]+)?")
KEY_SHARE = 0.6          # a need's key words: those at least this share as rare as its rarest word


def words(text: str) -> list[str]:
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text.casefold())
    out = []
    for w in _WORD.findall(text):
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss") and "@" not in w:
            w = w[:-1]
        out.append(w)
    return out


def region_text(r: Region) -> str:
    if isinstance(r, Table):
        parts = [r.caption.raw if r.caption else ""]
        parts += [p.raw for line in r.head for p in line] + [p.raw for p in r.labels.values()]
        parts += [p.raw for p in r.unread.values()]
        return "\n".join(parts)
    return r.raw


def has_numbers(r: Region) -> bool:
    return bool(r.cells) if isinstance(r, Table) else bool(r.numbers)


class Index:
    def __init__(self, docs: dict[str, Doc]) -> None:
        self.docs = docs
        self.regions: dict[str, Region] = {rid: r for d in docs.values() for rid, r in d.regions.items()}
        self.bag: dict[str, set[str]] = {rid: set(words(region_text(r))) for rid, r in self.regions.items()}
        seen: Counter = Counter(w for bag in self.bag.values() for w in bag)
        n = max(len(self.bag), 1)
        self.weight = {w: math.log(1 + n / c) for w, c in seen.items()}
        self.unseen = math.log(1 + n)

    def w(self, word: str) -> float:
        return self.weight.get(word, self.unseen)

    def need_words(self, need: Need) -> list[str]:
        return list(dict.fromkeys(words(need.text) + words(need.quote)))

    def key_words(self, need: Need) -> list[str]:
        """The need's rare words that occur somewhere in the corpus (a word no region has cannot locate anything)."""
        known = [w for w in self.need_words(need) if w in self.weight]
        if not known:
            return []
        top = max(self.w(w) for w in known)
        return [w for w in known if self.w(w) >= KEY_SHARE * top]

    def match(self, rid: str, need: Need) -> float:
        ws = self.need_words(need)
        total = sum(self.w(w) for w in ws)
        return sum(self.w(w) for w in ws if w in self.bag[rid]) / total if total else 0.0

    def covers(self, rid: str, need: Need) -> bool:
        return any(w in self.bag[rid] for w in self.key_words(need))

    def rank(self, spec: Spec, exclude: set[str] | None = None, items: list[Need] | None = None,
             papers: set[str] | None = None) -> list[tuple[str, float]]:
        needs = spec.needs if items is None else [n for n in items if n.role != "option"]
        options = spec.options if items is None else [n for n in items if n.role == "option"]
        out = []
        for rid, r in self.regions.items():
            if (exclude and rid in exclude) or not has_numbers(r) or (papers is not None and r.paper not in papers):
                continue
            score = sum(self.match(rid, n) for n in needs)
            score += max((self.match(rid, o) for o in options), default=0.0)
            if score > 0:
                out.append((rid, round(score, 4)))
        out.sort(key=lambda x: (-x[1], x[0]))
        return out

    def covering(self, spec: Spec) -> list[str]:
        """Regions with numbers that hold a key word of the measure need and of every thing need (or, when the
        question names options, of at least one option)."""
        must = [n for n in spec.needs if n.role in ("measure", "thing") and self.key_words(n)]
        if not any(n.role == "thing" for n in must) or not any(n.role == "measure" for n in must):
            must = [n for n in spec.needs if self.key_words(n)]      # no measure or no item named: every need
        if not must:
            return []
        out = []
        for rid, r in self.regions.items():
            if not has_numbers(r) or not all(self.covers(rid, n) for n in must):
                continue
            if spec.options and not any(self.covers(rid, o) for o in spec.options):
                continue
            out.append(rid)
        return out

    def unlocated(self, spec: Spec) -> list[Need]:
        """Needs and options none of whose words occur in any region: the question's wording finds nothing for them."""
        return [n for n in spec.items() if not any(w in self.weight for w in self.need_words(n))]

    def mentions(self, need: Need, paper: str, exclude: set[str]) -> list[str]:
        """Regions of one paper (with or without numbers) that hold a key word of the need."""
        return [rid for rid, r in self.regions.items()
                if r.paper == paper and rid not in exclude and self.covers(rid, need)]
