"""Structure-preserving reading of one paper.md, all code: every table becomes a grid whose caption, header
cells, row labels and value cells each keep their exact character offsets; every other paragraph becomes a text
region whose numbers are listed with offsets.

    doc = read_paper("P2", text)
    doc.regions["P2/T1"].cells["r2", "c1"].value      # Decimal, with .start/.end into paper.md

Nothing is interpreted here: a row label such as "Array B (tilt 35 deg)" stays one raw string. What a label means for
a question is decided later (bind.py) and never changes the raw text. `text[part.start:part.end] == part.raw` holds
for every part (checked by `check`).

A table is `regular` when every row has as many cells as the header; only a regular table may be used to enumerate
candidates (execute.py), because a row that could not be read may hide a value.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

_BLOCK = re.compile(r"[^\n]+(?:\n[^\n]+)*")
_CAPTION = re.compile(r"^\s*(?:\*\*|__|\*|_)?(?:Table|Tab\.)\s+\w+[.:]", re.I)
_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_NUMBER = re.compile(r"(?<![\w.@/])(?<!\w[-–])[-−+]?\d+(?:,\d{3})*(?:\.\d+)?(?![\w@]|\.\d)")
_MARK = re.compile(r"^(\*\*|__|\*|_)(.*)\1$", re.S)
_EMPTY = {"", "-", "–", "—", "n/a", "na", "n.a."}
_SPREAD = re.compile(r"(?:±|\+/-|\+-)\s*([-−+]?\d+(?:,\d{3})*(?:\.\d+)?)")
_UNIT = re.compile(r"^\s*(%|[A-Za-zµ°]{1,6})\b")


@dataclass(frozen=True)
class Part:
    """A piece of the paper with its place: raw == paper[start:end]."""
    raw: str
    start: int
    end: int


@dataclass(frozen=True)
class Value:
    """One number as printed: a table cell or a number inside a sentence."""
    part: Part                 # the whole cell (table) or the number alone (text)
    value: Decimal
    shown: str                 # the number as printed, without marks or spread ("0.452")
    spread: str = ""           # the part after "±", when printed
    unit: str = ""             # a unit printed right after the number ("%", "ms"); "" when none
    marked: bool = False       # printed in bold or italics


@dataclass
class Table:
    id: str
    paper: str
    section: str
    start: int
    end: int
    caption: Part | None
    head: list[list[Part]]                      # header lines, top first; one Part per column (column 0 = labels)
    labels: dict[str, Part]                     # row id -> row label ("r1" ...)
    cells: dict[tuple[str, str], Value]         # (row id, column id) -> value; empty and unreadable cells are absent
    blank: set[tuple[str, str]]                 # cells the paper leaves empty ("–")
    unread: dict[tuple[str, str], Part]         # cells with text that is not one number (kept raw)
    regular: bool
    kind: str = "table"

    @property
    def columns(self) -> list[str]:
        return [f"c{i}" for i in range(1, len(self.head[0]))] if self.head else []

    @property
    def rows(self) -> list[str]:
        return list(self.labels)

    def header(self, col: str) -> str:
        i = int(col[1:])
        return " / ".join(line[i].raw for line in self.head if i < len(line) and line[i].raw)

    def header_parts(self, col: str) -> list[Part]:
        i = int(col[1:])
        return [line[i] for line in self.head if i < len(line) and line[i].raw]


@dataclass
class Text:
    id: str
    paper: str
    section: str
    start: int
    end: int
    raw: str
    numbers: dict[str, Value]                   # "n1" ... in reading order
    kind: str = "text"


Region = Table | Text


@dataclass
class Doc:
    paper: str
    text: str
    title: str
    regions: dict[str, Region] = field(default_factory=dict)

    def tables(self) -> list[Table]:
        return [r for r in self.regions.values() if isinstance(r, Table)]


def _number(raw: str) -> tuple[Decimal, str] | None:
    m = _NUMBER.search(raw)
    if not m:
        return None
    try:
        return Decimal(m.group().replace(",", "").replace("−", "-")), m.group().replace("−", "-")
    except InvalidOperation:
        return None


def _cell_value(part: Part) -> Value | None:
    """The one number of a table cell (marks and a "± spread" allowed), or None when the cell is not one number."""
    body = part.raw.strip()
    marked = False
    m = _MARK.match(body)
    if m:
        body, marked = m.group(2).strip(), True
    spread = ""
    sm = _SPREAD.search(body)
    if sm:
        spread = sm.group(1)
        body = (body[:sm.start()] + body[sm.end():]).strip()
    nm = _NUMBER.search(body)
    if not nm:
        return None
    before, after = body[:nm.start()].strip(), body[nm.end():].strip()
    um = _UNIT.match(after)
    unit = um.group(1) if um else ""
    rest = after[um.end():].strip() if um else after
    if before or rest:
        return None
    got = _number(nm.group())
    return None if got is None else Value(part, got[0], got[1], spread, unit, marked)


def _line_cells(line: str, at: int) -> list[Part]:
    """The cells of one table line as Parts (inner text without the padding), `at` = the line's offset."""
    out: list[Part] = []
    bars = [i for i, ch in enumerate(line) if ch == "|" and (i == 0 or line[i - 1] != "\\")]
    if not bars:
        return out
    if line[:bars[0]].strip():
        bars = [-1, *bars]
    if line[bars[-1] + 1:].strip():
        bars = [*bars, len(line)]
    for a, b in zip(bars, bars[1:], strict=False):
        inner = line[a + 1:b]
        lead = len(inner) - len(inner.lstrip())
        body = inner.strip()
        out.append(Part(body, at + a + 1 + lead, at + a + 1 + lead + len(body)))
    return out


def _table(paper: str, rid: str, section: str, text: str, start: int, end: int, caption: Part | None) -> Table:
    lines, at = [], start
    for line in text[start:end].split("\n"):
        if line.lstrip().startswith("|"):
            lines.append((line, at))
        at += len(line) + 1
    rule = next((i for i, (line, _) in enumerate(lines) if _RULE.match(line)), None)
    head_lines = lines[:rule] if rule else lines[:1]
    body_lines = lines[rule + 1:] if rule is not None else lines[1:]
    head = [_line_cells(line, at) for line, at in head_lines]
    width = len(head[0]) if head else 0
    labels: dict[str, Part] = {}
    cells: dict[tuple[str, str], Value] = {}
    blank: set[tuple[str, str]] = set()
    unread: dict[tuple[str, str], Part] = {}
    regular = bool(head) and width >= 2 and all(len(h) == width for h in head)
    for n, (line, at) in enumerate(body_lines, 1):
        parts = _line_cells(line, at)
        if len(parts) != width:
            regular = False
        if not parts:
            continue
        row = f"r{n}"
        labels[row] = parts[0]
        for i, part in enumerate(parts[1:], 1):
            key = (row, f"c{i}")
            if part.raw.strip().lower() in _EMPTY:
                blank.add(key)
                continue
            value = _cell_value(part)
            if value is None:
                unread[key] = part
            else:
                cells[key] = value
    return Table(rid, paper, section, start, end, caption, head, labels, cells, blank, unread, regular)


def _text_numbers(raw: str, start: int) -> dict[str, Value]:
    out: dict[str, Value] = {}
    for m in _NUMBER.finditer(raw):
        got = _number(m.group())
        if got is None:
            continue
        if raw[max(0, m.start() - 1):m.start()] == "[" or raw[m.end():m.end() + 1] == "]":
            continue                      # a citation mark such as [4], not a reported number
        um = re.match(r"\s?(%)", raw[m.end():])
        part = Part(m.group(), start + m.start(), start + m.end())
        out[f"n{len(out) + 1}"] = Value(part, got[0], got[1], unit=um.group(1) if um else "")
    return out


def read_paper(paper: str, text: str) -> Doc:
    """The regions of one paper in reading order: tables "<paper>/T<n>" (with the caption paragraph just above),
    other paragraphs "<paper>/x<n>". Headings are not regions; each region remembers the heading above it."""
    title = re.search(r"^#\s+(.+)$", text, re.M)
    doc = Doc(paper, text, title.group(1).strip() if title else "")
    section = ""
    pending: tuple[int, int] | None = None
    n_table = n_text = 0

    def flush() -> None:
        nonlocal pending, n_text
        if pending is not None:
            n_text += 1
            a, b = pending
            rid = f"{paper}/x{n_text}"
            doc.regions[rid] = Text(rid, paper, section, a, b, text[a:b], _text_numbers(text[a:b], a))
            pending = None

    for m in _BLOCK.finditer(text):
        block = m.group()
        if not block.strip():
            continue
        if block.lstrip().startswith("#") and "\n" not in block.strip():
            flush()
            section = block.strip().lstrip("#").strip()
            continue
        if any(line.lstrip().startswith("|") for line in block.split("\n")):
            caption = None
            start = m.start()
            if pending is not None:
                a, b = pending
                caption, start, pending = Part(text[a:b], a, b), a, None
            n_table += 1
            rid = f"{paper}/T{n_table}"
            doc.regions[rid] = _table(paper, rid, section, text, m.start(), m.end(), caption)
            doc.regions[rid].start = start
            continue
        flush()
        if _CAPTION.match(block):
            pending = (m.start(), m.end())
        else:
            n_text += 1
            rid = f"{paper}/x{n_text}"
            doc.regions[rid] = Text(rid, paper, section, m.start(), m.end(), block, _text_numbers(block, m.start()))
    flush()
    return doc


def check(doc: Doc) -> list[str]:
    """Every Part points at exactly its text; returns the ids of regions where this fails (empty = all good)."""
    bad = []
    for rid, r in doc.regions.items():
        parts: list[Part] = []
        if isinstance(r, Table):
            parts += [p for line in r.head for p in line] + list(r.labels.values()) + [v.part for v in r.cells.values()]
            if r.caption:
                parts.append(r.caption)
        else:
            parts += [Part(r.raw, r.start, r.end)] + [v.part for v in r.numbers.values()]
        if any(doc.text[p.start:p.end] != p.raw for p in parts):
            bad.append(rid)
    return bad


def read_corpus(papers: dict[str, str]) -> dict[str, Doc]:
    return {pid: read_paper(pid, text) for pid, text in papers.items()}
