"""On-demand search over the loaded documents: ripgrep (literal/regex) and RapidFuzz (fuzzy). Pure, no rendering.
Only line numbers come from ripgrep; chars are recomputed from the in-memory text."""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from .corpus import Corpus


@dataclass
class Hit:
    alias: str
    line: int
    start_char: int            # match inside the line when known, else the whole line (absolute chars)
    end_char: int
    query: str
    score: float | None = None
    queries: list[str] = field(default_factory=list)


@dataclass
class SearchResult:
    hits: list[Hit] = field(default_factory=list)          # the requested page
    per_doc_counts: dict[str, dict[str, int]] = field(default_factory=dict)
    total: int = 0
    truncated: bool = False
    next_offset: int | None = None
    errors: list[str] = field(default_factory=list)


def _num(alias: str) -> int:
    return int(alias[1:])


def _match_span(mode: str, query: str, line: str, case: bool) -> tuple[int, int] | None:
    """Where the query sits in the line (Python view); None when unknown."""
    try:
        if mode == "literal":
            i = (line if case else line.lower()).find(query if case else query.lower())
            return (i, i + len(query)) if i >= 0 and len(line) == len(line.lower()) else None
        m = re.search(query, line, 0 if case else re.I)
        return (m.start(), m.end()) if m and m.end() > m.start() else None
    except re.error:
        return None


def _rg(corpus: Corpus, query: str, mode: str, aliases: list[str], case: bool, timeout: float, errors: list[str]):
    cmd = ["rg", "--json", "--no-ignore", "--hidden", "--line-number", "--regex-size-limit", "1M"]
    if not case:
        cmd.append("-i")
    if mode == "literal":
        cmd.append("-F")
    cmd += ["-e", query, "--"] + [str(corpus.docs[a].path) for a in aliases]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=False)
    except subprocess.TimeoutExpired:
        errors.append(f"search for {query!r} timed out after {timeout}s")
        return
    except FileNotFoundError:
        errors.append("ripgrep (rg) is not installed")
        return
    if p.returncode == 2 and not p.stdout.strip():
        errors.append(f"bad {mode} query {query!r}: {p.stderr.strip().splitlines()[0] if p.stderr.strip() else 'error'}")
        return
    by_path = {str(corpus.docs[a].path): a for a in aliases}
    for raw in p.stdout.splitlines():
        ev = json.loads(raw)
        if ev.get("type") == "match":
            d = ev["data"]
            yield by_path[d["path"]["text"]], d["line_number"]


def search(corpus: Corpus, queries: list[str], mode: str = "literal", docs: list[str] | None = None,
           case: bool = False, context: int = 0, offset: int = 0, limit: int = 30, fuzzy_threshold: int = 85,
           max_hits: int = 2000, timeout: float = 10) -> SearchResult:
    res = SearchResult()
    if mode not in ("literal", "regex", "fuzzy"):
        res.errors.append(f"unknown mode {mode!r}; use literal, regex or fuzzy")
        return res
    try:
        aliases = sorted((corpus.get(a).alias for a in docs), key=_num) if docs else sorted(corpus.docs, key=_num)
    except KeyError as e:
        res.errors.append(str(e.args[0]))
        return res
    found: dict[tuple[str, int], Hit] = {}
    for q in queries:
        if not q.strip():
            res.errors.append("empty query ignored")
            continue
        counts = 0
        if mode == "fuzzy":
            ql = q.lower()
            raw_hits = []
            for a in aliases:
                d = corpus.docs[a]
                for ln in range(1, d.n_lines + 1):
                    s, e = d.line_text(ln)
                    if e - s < 3:
                        continue
                    line = d.text[s:e]
                    al = fuzz.partial_ratio_alignment(ql, line.lower())
                    if al and al.score >= fuzzy_threshold:
                        raw_hits.append((a, ln, al.score, (min(al.dest_start, len(line)), min(al.dest_end, len(line)))))
        else:
            raw_hits = [(a, ln, None, None) for a, ln in _rg(corpus, q, mode, aliases, case, timeout, res.errors)]
        for a, ln, score, sp in raw_hits:
            if counts >= max_hits:
                res.truncated = True
                break
            d = corpus.docs[a]
            s, e = d.line_text(ln)
            sp = sp or _match_span(mode, q, d.text[s:e], case)
            hs, he = (s + sp[0], s + sp[1]) if sp and sp[1] > sp[0] else (s, e)
            if e <= s:
                continue                                           # a blank line is never a hit
            counts += 1
            res.per_doc_counts.setdefault(a, {})[q] = res.per_doc_counts.get(a, {}).get(q, 0) + 1
            h = found.get((a, ln))
            if h is None:
                found[(a, ln)] = Hit(a, ln, hs, he, q, score, [q])
            elif q not in h.queries:
                h.queries.append(q)
                if score is not None and (h.score is None or score > h.score):
                    h.score = score
    per_doc: dict[str, list[Hit]] = {}
    for (a, _), h in sorted(found.items(), key=lambda kv: (_num(kv[0][0]), kv[0][1])):
        per_doc.setdefault(a, []).append(h)
    ordered, level = [], 0
    while True:
        row = [per_doc[a][level] for a in sorted(per_doc, key=_num) if level < len(per_doc[a])]
        if not row:
            break
        ordered += row
        level += 1
    res.total = len(ordered)
    offset = max(0, offset)
    res.hits = ordered[offset:offset + limit]
    end = offset + len(res.hits)
    res.next_offset = end if end < res.total else None
    res.truncated = res.truncated or res.next_offset is not None
    return res
