"""Structural reading of one paper.md, code only: sections, paragraphs, tables, figures, references, each with a
stable id and its exact place in the file. Nothing here decides what a value means for a question.

    doc = read_paper("P22", text)
    t = doc.objects["P22/T2"]                  # Table
    t.rows[7].cells[1].value.value             # Decimal; doc.text[cell.start:cell.end] == cell.raw

Ids: sections "P22/s4.3" (heading number, else a slug), paragraphs "P22/p14", tables "P22/T2" (the printed number;
"P22/Tx3" when no caption gives one), rows "r1..", columns "c1..", cells "P22/T2/r8c2", notes "P22/T2/n1", figures
"P22/G1", references "P22/ref3", numbers in a paragraph "P22/p14#2".

Tables come as Markdown pipe tables or as HTML tables. What the reader does, and tells:
  header levels      HTML: the <thead> rows with colspan/rowspan. Pipe: the line above the rule; when that line has
                     empty cells and the first body line holds names and no number, or numbers only with an empty
                     corner ("| | 10 | 100 |"), the body line is the second header level and each group name is
                     carried to the empty cells on its right (flag "header-filled"). The same for HTML when a name
                     in the lowest header row spans columns.
  row groups         a body line with one filled cell (text, or a number alone such as "2021") names the group of
                     the lines below (flag "group-lines"); an HTML cell with rowspan in a leading column belongs to
                     every row it spans.
  captions           only a caption line counts: "Table N." / "Table N:" / "**Table N.**" (a sentence that merely
                     starts with "Table 2 reports ..." is prose).
  continued tables   a block captioned "Table N (continued)" with the same header is appended to Table N.
  notes              lines right under a table that start with a mark (†, ‡, §, *, a superscript); marks at the
                     end of a cell or label are linked to their note.
  cells              number, number ± spread, number [low, high], number with unit, thousands separators, bold.
Where structure cannot be trusted the reader says so instead of guessing: a row whose cell count differs from the
header is kept raw and marked `broken` (its numbers are listed, not assigned to columns); a cell that starts with
a number but is not one of the known shapes is `unread`. `check(doc)` proves every part points at its own text.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

NUM = r"[-−+]?\d+(?:,\d{3})*(?:\.\d+)?"
NUMBER = re.compile(r"(?<![\w.@/])(?<!\w[-–])" + NUM + r"(?![\w@]|\.\d)")
HEAD = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
CAPTION = re.compile(r"^\s*(?:\*\*|__)?\s*(Table|Figure|Fig\.)\s+(\d+)\s*(\(continued\))?\s*(?:[.:]\s*(?:\*\*|__)?|(?:\*\*|__))\s*(.*)$", re.S | re.I)
RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
IMAGE = re.compile(r"^\s*!\[[^\]]*\]\([^)]*\)\s*$")
MARKS = "†‡§¶*"
NOTE = re.compile(r"^\s*([" + MARKS + r"]|\^?[a-z]\)|[¹²³⁴⁵ᵃᵇᶜ])\s+\S")
EMPTY = {"", "-", "–", "—", "n/a", "na", "n.a."}
CELL = re.compile(
    r"^(?P<v>" + NUM + r")\s*(?P<m1>[" + re.escape(MARKS) + r"]*)\s*(?P<u1>%|[A-Za-zµ°]{1,3}(?![A-Za-z]))?\s*"
    r"(?:(?:±|\+/-)\s*(?P<s>" + NUM + r")|[\[(]\s*(?P<lo>" + NUM + r")\s*[,;–-]\s*(?P<hi>" + NUM + r")\s*[\])])?\s*"
    r"(?P<u2>%|[A-Za-zµ°]{1,3}(?![A-Za-z]))?\s*(?P<m2>[" + re.escape(MARKS) + r"]*)$")
TAG = re.compile(r"<[^>]+>")
REF = re.compile(r"\b(Table|Figure|Fig\.)\s+(\d+)")


def dec(s: str) -> Decimal | None:
    try:
        return Decimal(s.replace(",", "").replace("−", "-"))
    except InvalidOperation:
        return None


@dataclass
class Value:
    """One printed number: `start`/`end` point at the number itself."""
    value: Decimal
    shown: str
    start: int
    end: int
    unit: str = ""
    spread: Decimal | None = None
    low: Decimal | None = None
    high: Decimal | None = None


@dataclass
class Cell:
    id: str
    raw: str                      # the cell exactly as it stands in the file
    start: int
    end: int
    text: str                     # raw without bold marks, tags and trailing note marks
    value: Value | None = None
    marks: list[str] = field(default_factory=list)
    bold: bool = False
    blank: bool = False           # the paper leaves the cell empty ("–")
    unread: bool = False          # starts like a number but is not one of the known shapes


@dataclass
class Row:
    id: str
    cells: list[Cell]             # one per column when not broken
    group: str = ""
    start: int = 0
    end: int = 0
    broken: str = ""              # why the row could not be laid over the columns ("" = fine)
    raw: str = ""

    def texts(self) -> list[str]:
        return [c.text for c in self.cells if c.text and c.value is None and not c.blank]


@dataclass
class Note:
    id: str
    mark: str
    text: str
    start: int
    end: int


@dataclass
class Table:
    id: str
    paper: str
    section: str
    start: int
    end: int
    number: str
    caption: str
    caption_at: tuple[int, int] | None
    header: list[list[str]]       # per column: header path, top level first
    rows: list[Row]
    notes: list[Note]
    flags: list[str]
    form: str                     # "pipe" | "html"
    spans: list[tuple[int, int]] = field(default_factory=list)     # the blocks the table was read from
    kind: str = "table"

    @property
    def columns(self) -> list[str]:
        return [f"c{i + 1}" for i in range(len(self.header))]

    def head(self, ci: int) -> str:
        return " > ".join(x for x in self.header[ci] if x)

    def cell(self, row: str, col: str) -> Cell | None:
        r = next((x for x in self.rows if x.id == row), None)
        i = int(col[1:]) - 1
        return r.cells[i] if r and not r.broken and 0 <= i < len(r.cells) else None


@dataclass
class Para:
    id: str
    paper: str
    section: str
    start: int
    end: int
    text: str
    numbers: list[Value]
    refs: list[str] = field(default_factory=list)       # ids of the tables and figures the text names
    kind: str = "text"


@dataclass
class Figure:
    id: str
    paper: str
    section: str
    start: int
    end: int
    number: str
    caption: str
    kind: str = "figure"


@dataclass
class Section:
    id: str
    paper: str
    title: str
    level: int
    start: int
    end: int
    parent: str = ""
    items: list[str] = field(default_factory=list)      # ids of paragraphs, tables, figures, sub-sections in order
    kind: str = "section"


@dataclass
class Doc:
    paper: str
    text: str
    title: str
    byline: str
    objects: dict[str, object] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)       # paragraphs, tables and figures in reading order
    sections: list[str] = field(default_factory=list)

    def tables(self) -> list[Table]:
        return [o for o in self.objects.values() if isinstance(o, Table)]


# ---------------------------------------------------------------------------------------------- cells

def _outside_tags(raw: str, needle: str) -> int:
    """Offset of `needle` in `raw` at a place that is not inside an HTML tag."""
    tags = [(m.start(), m.end()) for m in TAG.finditer(raw)]
    at = raw.find(needle)
    while at >= 0 and any(a < at + len(needle) and at < b for a, b in tags):
        at = raw.find(needle, at + 1)
    return at


def parse_cell(cid: str, raw: str, start: int) -> Cell:
    """One table cell. `raw` is the inner text as written; `start` its offset in the file."""
    c = Cell(cid, raw, start, start + len(raw), "")
    sup = [x.strip() for x in re.findall(r"<sup>(.*?)</sup>", raw, re.S | re.I)]
    body = re.sub(r"<sup>.*?</sup>", "", raw, flags=re.S | re.I)             # a raised mark is never part of the number
    c.bold = bool(re.search(r"<b>|<strong>|\*\*", body))
    plain = html.unescape(TAG.sub("", body).replace("**", "")).strip()
    if not re.match(NUM, plain.lstrip("*")):
        plain = re.sub(r"^\*(.+)\*$", r"\1", plain)
    if plain.lower() in EMPTY and not sup:
        c.blank = True
        return c
    m = CELL.match(plain)
    at = _outside_tags(raw, m.group("v")) if m else -1
    if m and dec(m.group("v")) is not None and at >= 0:
        c.value = Value(dec(m.group("v")), m.group("v").replace("−", "-"), start + at, start + at + len(m.group("v")),
                        unit=(m.group("u1") or m.group("u2") or ""),
                        spread=dec(m.group("s")) if m.group("s") else None,
                        low=dec(m.group("lo")) if m.group("lo") else None,
                        high=dec(m.group("hi")) if m.group("hi") else None)
        c.marks = list((m.group("m1") or "") + (m.group("m2") or "")) + [x for x in sup if x]
        c.text = plain
        return c
    tail = re.search(r"[" + re.escape(MARKS) + r"]+$", plain)
    if tail and len(plain) > len(tail.group()):
        c.marks, plain = list(tail.group()), plain[:tail.start()].rstrip()
    c.marks += [x for x in sup if x and x not in c.marks]
    c.text = plain
    # a cell that starts like a number (after a sign such as ~ < ( –) and holds no word is a number in a shape the
    # reader does not know: it is kept raw and marked, never read as text and never guessed
    c.unread = bool(re.match(r"^[~<>≈≤≥(±+*\-–−—\s]*\d", plain)) and not re.search(r"[^\W\d_]{2,}", plain)
    return c


def numbers_in(raw: str, start: int) -> list[Value]:
    out = []
    for m in NUMBER.finditer(raw):
        if raw[max(0, m.start() - 1):m.start()] == "[" and raw[m.end():m.end() + 1] in ("]", ","):
            continue                                  # a citation mark such as [4]
        if re.search(r"(?:Tables?|Figures?|Fig\.|Sections?|Eq\.|Equation)\s+$", raw[max(0, m.start() - 12):m.start()]):
            continue                                  # "Table 2", "Section 4.1": a reference, not a reported number
        v = dec(m.group())
        if v is None:
            continue
        um = re.match(r"\s?(%)", raw[m.end():])
        out.append(Value(v, m.group().replace("−", "-"), start + m.start(), start + m.end(), unit=um.group(1) if um else ""))
    return out


# ---------------------------------------------------------------------------------------------- pipe tables

def _pipe_line(line: str, at: int) -> list[tuple[str, int]]:
    bars = [i for i, ch in enumerate(line) if ch == "|" and (i == 0 or line[i - 1] != "\\")]
    if not bars:
        return []
    if line[:bars[0]].strip():
        bars = [-1, *bars]
    if line[bars[-1] + 1:].strip():
        bars = [*bars, len(line)]
    out = []
    for a, b in zip(bars, bars[1:], strict=False):
        inner = line[a + 1:b]
        lead = len(inner) - len(inner.lstrip())
        out.append((inner.strip(), at + a + 1 + lead))
    return out


def _has_number(cells: list[tuple[str, int]]) -> bool:
    return any(parse_cell("", raw, 0).value is not None or parse_cell("", raw, 0).unread for raw, _ in cells)


def _second_level(raws: list[str]) -> bool:
    """A body line that can only be the lower header level of a header whose upper level leaves columns unnamed:
    at least two names and no number ("Yield | Straw"), or numbers only with an empty corner ("| 10 | 100 | 1000")."""
    filled = [r for r in raws if TAG.sub("", r).strip()]
    if len(filled) < 2:
        return False
    if not _has_number([(r, 0) for r in filled]):
        return True
    return len(filled) < len(raws) and all(parse_cell("", r, 0).value is not None for r in filled)


def _grid_pipe(text: str, start: int, end: int) -> tuple[list[list[str]], list[tuple[list[tuple[str, int]], int, int]], list[str]]:
    """header paths, body lines [(cells, line start, line end)], flags"""
    lines, at = [], start
    for line in text[start:end].split("\n"):
        if line.strip().startswith("|"):
            lines.append((line, at))
        at += len(line) + 1
    rule = next((i for i, (ln, _) in enumerate(lines) if RULE.match(ln)), None)
    flags: list[str] = []
    if rule is None or rule == 0:
        flags.append("no-header-line")
        head_lines, body = [], [x for i, x in enumerate(lines) if i != rule]
    else:
        head_lines, body = lines[:rule], lines[rule + 1:]
    heads = [[c for c, _ in _pipe_line(ln, a)] for ln, a in head_lines]
    rows = [(_pipe_line(ln, a), a, a + len(ln)) for ln, a in body]
    width = len(heads[0]) if heads else (len(rows[0][0]) if rows else 0)
    if heads and len(heads) == 1 and "" in heads[0][1:] and rows and len(rows[0][0]) == width \
            and _second_level([c for c, _ in rows[0][0]]):
        heads.append([c for c, _ in rows[0][0]])
        rows = rows[1:]
        flags.append("header-filled")
    paths = _paths(heads, width)
    return paths, rows, flags


def _paths(heads: list[list[str]], width: int) -> list[list[str]]:
    """Header paths per column; an empty cell of an upper level takes the name on its left when the level below
    names the column (a group name that spans several columns)."""
    paths: list[list[str]] = [[] for _ in range(width)]
    for li, level in enumerate(heads):
        last = ""
        for ci in range(width):
            name = TAG.sub("", level[ci]).replace("**", "").strip() if ci < len(level) else ""
            below = any(ci < len(h) and h[ci].strip() for h in heads[li + 1:])
            if name:
                last = name
            elif below and last and li < len(heads) - 1:
                name = last
            else:
                last = last if below else ""
            if name:
                paths[ci].append(name)
    return [p or [""] for p in paths]


# ---------------------------------------------------------------------------------------------- HTML tables

def _grid_html(text: str, start: int, end: int) -> tuple[list[list[str]], list[tuple[list[tuple[str, int]], int, int]], list[str], list[tuple[int, str]]]:
    """header paths, body lines, flags, group names carried by rowspan: [(body line index, group)]"""
    block = text[start:end]
    flags: list[str] = []
    trs = list(re.finditer(r"<tr[^>]*>(.*?)</tr>", block, re.S | re.I))
    if not trs or block.lower().count("<tr") != len(trs):
        return [], [], ["html-not-read"], []
    thead = re.search(r"<thead[^>]*>(.*?)</thead>", block, re.S | re.I)
    head_rows, body_rows = [], []
    for tr in trs:
        cells = [(m.group(1), m.group(2), m.group(3), start + tr.start(1) + m.start(3))
                 for m in re.finditer(r"<(t[dh])([^>]*)>(.*?)</\1>", tr.group(1), re.S | re.I)]
        in_head = thead is not None and thead.start(1) <= tr.start() < thead.end(1)
        if thead is None and cells and all(c[0].lower() == "th" for c in cells) and not body_rows:
            in_head = True
        (head_rows if in_head else body_rows).append((cells, start + tr.start(), start + tr.end()))

    def span(attrs: str, name: str) -> int:
        m = re.search(name + r'\s*=\s*"?(\d+)', attrs, re.I)
        return int(m.group(1)) if m else 1

    # a name in the lowest header row that spans columns leaves them unnamed: the first body line may be the level below
    if head_rows and body_rows and any(span(c[1], "colspan") > 1 for c in head_rows[-1][0]) \
            and all(span(c[1], "colspan") == 1 for c in body_rows[0][0]) and _second_level([c[2] for c in body_rows[0][0]]):
        head_rows.append(body_rows.pop(0))
        flags.append("header-filled")

    def lay(rows_: list) -> list[dict[int, tuple[str, int, int, int]]]:
        """Expand colspan/rowspan: per row {column: (inner html, offset, rowspan origin row, colspan)}"""
        out: list[dict[int, tuple[str, int, int, int]]] = [dict() for _ in rows_]
        for ri, (cells, _a, _b) in enumerate(rows_):
            ci = 0
            for _tag, attrs, inner, at in cells:
                while ci in out[ri]:
                    ci += 1
                cs, rs = span(attrs, "colspan"), span(attrs, "rowspan")
                for dr in range(rs):
                    for dc in range(cs):
                        if ri + dr < len(out):
                            out[ri + dr][ci + dc] = (inner, at, ri, cs)
                ci += cs
        return out

    hl = lay(head_rows)
    width = max((max(r) + 1 for r in hl if r), default=0)
    bl = lay(body_rows)
    width = max([width] + [max(r) + 1 for r in bl if r])
    levels = []
    for ri, r in enumerate(hl):
        levels.append([TAG.sub("", r[ci][0]).strip() if ci in r and (r[ci][2] == ri or ri == len(hl) - 1 and False) else "" for ci in range(width)])
    paths: list[list[str]] = [[] for _ in range(width)]
    for ci in range(width):
        for ri, r in enumerate(hl):
            if ci in r and r[ci][2] == ri:
                name = html.unescape(TAG.sub("", r[ci][0])).strip()
                if name:
                    paths[ci].append(name)
            elif ci in r and r[ci][2] != ri:
                continue                        # the cell above spans down: its name is already on the path
    rows: list[tuple[list[tuple[str, int]], int, int]] = []
    groups: list[tuple[int, str]] = []
    for ri, (cells, a, b) in enumerate(body_rows):
        r = bl[ri]
        if len(cells) == 1 and span(cells[0][1], "colspan") >= max(2, width):
            rows.append(([(cells[0][2], cells[0][3])] + [("", cells[0][3])] * (width - 1), a, b))     # a group line
            continue
        line: list[tuple[str, int]] = []
        for ci in range(width):
            if ci not in r:
                break
            inner, at, origin, _cs = r[ci]
            if origin != ri:                    # a cell spanning down from an earlier row (a row group)
                line.append(("\x00" + inner, at))
            else:
                line.append((inner, at))
        if len(line) != width or len(r) != width:
            line = [(c[2], c[3]) for c in cells]              # keep what is written; the row will be marked broken
        rows.append((line, a, b))
    _ = levels
    return [p or [""] for p in paths], rows, flags, groups


# ---------------------------------------------------------------------------------------------- one table

def build_table(paper: str, tid: str, section: str, text: str, start: int, end: int, form: str) -> Table:
    if form == "html":
        paths, lines, flags, _g = _grid_html(text, start, end)
    else:
        paths, lines, flags = _grid_pipe(text, start, end)
    t = Table(tid, paper, section, start, end, "", "", None, paths, [], [], flags, form, [(start, end)])
    add_rows(t, text, lines)
    return t


def add_rows(t: Table, text: str, lines: list) -> None:
    width = len(t.header)
    group = ""
    for cells, a, b in lines:
        filled = [(i, raw) for i, (raw, _) in enumerate(cells) if TAG.sub("", raw.replace("\x00", "")).strip()]
        if len(cells) == width and len(filled) == 1 and width > 1:       # also a number alone ("2021"): no row without a label
            group = TAG.sub("", filled[0][1]).strip().strip("*_ ")
            if "group-lines" not in t.flags:
                t.flags.append("group-lines")
            continue
        rid = f"r{len(t.rows) + 1}"
        row = Row(rid, [], group, a, b, raw=text[a:b])
        if len(cells) != width:
            row.broken = f"{len(cells)} cells under {width} columns"
            row.cells = [parse_cell(f"{t.id}/{rid}x{i + 1}", raw, at) for i, (raw, at) in enumerate(cells)]
            if "broken-rows" not in t.flags:
                t.flags.append("broken-rows")
        else:
            for i, (raw, at) in enumerate(cells):
                spanned = raw.startswith("\x00")
                c = parse_cell(f"{t.id}/{rid}c{i + 1}", raw.lstrip("\x00"), at)
                if spanned and "row-spans" not in t.flags:
                    t.flags.append("row-spans")
                row.cells.append(c)
        if any(c.unread for c in row.cells) and "unread-cells" not in t.flags:
            t.flags.append("unread-cells")
        t.rows.append(row)


# ---------------------------------------------------------------------------------------------- the paper

def read_paper(paper: str, text: str) -> Doc:
    title = re.search(r"^#\s+(.+)$", text, re.M)
    doc = Doc(paper, text, title.group(1).strip() if title else "", "")
    blocks = [(m.start(), m.end(), m.group()) for m in re.finditer(r"[^\n]+(?:\n[^\n]+)*", text)]
    stack: list[Section] = []
    used_ids: set[str] = set()
    n_para = n_fig = n_anon = 0
    last_table: Table | None = None
    by_number: dict[str, Table] = {}
    pending_caption: tuple[str, str, bool, str, int, int] | None = None     # kind, number, continued, text, a, b
    after_table: Table | None = None            # the table just read: a caption or notes may follow it
    pending_image: tuple[int, int] | None = None

    def section_id() -> str:
        return stack[-1].id if stack else ""

    def attach(oid: str) -> None:
        doc.order.append(oid)
        if stack:
            stack[-1].items.append(oid)

    def add_para(a: int, b: int, raw: str) -> None:
        nonlocal n_para
        n_para += 1
        pid = f"{paper}/p{n_para}"
        doc.objects[pid] = Para(pid, paper, section_id(), a, b, raw, numbers_in(raw, a))
        attach(pid)

    def flush_caption() -> None:
        nonlocal pending_caption
        if pending_caption is not None:
            _k, _n, _c, _t, a, b = pending_caption
            add_para(a, b, text[a:b])
            pending_caption = None

    for a, b, block in blocks:
        first = block.split("\n", 1)[0]
        hm = HEAD.match(block) if "\n" not in block else None
        if hm:
            flush_caption()
            after_table = None
            level, name = len(hm.group(1)), hm.group(2)
            if level == 1 and not doc.sections and not stack:
                continue                                         # the title line
            num = re.match(r"^(\d+(?:\.\d+)*)\s+", name)
            sid = f"{paper}/s{num.group(1)}" if num else f"{paper}/s-{re.sub(r'[^a-z]+', '-', name.lower()).strip('-')[:24]}"
            while sid in used_ids:
                sid += "+"
            used_ids.add(sid)
            while stack and stack[-1].level >= level:
                stack[-1].end = a
                stack.pop()
            s = Section(sid, paper, name, level, a, len(text), parent=stack[-1].id if stack else "")
            if stack:
                stack[-1].items.append(sid)
            doc.objects[sid] = s
            doc.sections.append(sid)
            stack.append(s)
            continue
        if not doc.sections and not doc.byline and not block.startswith("#"):
            doc.byline = block.strip()
            continue
        is_pipe = sum(1 for ln in block.split("\n") if ln.strip().startswith("|")) >= 2
        is_html = bool(re.match(r"\s*<table", block, re.I))
        cm = CAPTION.match(block) if not (is_pipe or is_html) else None
        if is_pipe or is_html:
            cap, pending_caption = pending_caption, None
            if cap and cap[0] != "table":
                add_para(cap[4], cap[5], text[cap[4]:cap[5]])
                cap = None
            number, cont = (cap[1], cap[2]) if cap else ("", False)
            base = by_number.get(number) if cont else None
            new = build_table(paper, "", section_id(), text, a, b, "html" if is_html else "pipe")
            if base is not None and new.header == base.header:
                _join(doc, base, new, stack)
                after_table = base
                continue
            if number and number not in by_number:
                tid = f"{paper}/T{number}"
            else:
                n_anon += 1
                tid = f"{paper}/Tx{n_anon}"
            new.id = tid
            for r in new.rows:
                for i, c in enumerate(r.cells):
                    c.id = f"{tid}/{r.id}{'x' if r.broken else 'c'}{i + 1}"
            if cap:
                new.number, new.caption, new.caption_at, new.start = number, cap[3], (cap[4], cap[5]), cap[4]
                by_number.setdefault(number, new)
                if cont and base is not None:
                    new.flags.append("continued-with-other-header")
            doc.objects[tid] = new
            attach(tid)
            last_table = after_table = new
            continue
        if cm and cm.group(1).lower().startswith("tab"):
            flush_caption()
            if after_table is not None and not after_table.caption and not cm.group(3):
                t = after_table                                   # a caption standing under its table
                t.number, t.caption, t.caption_at, t.end = cm.group(2), cm.group(4).strip(), (a, b), b
                if t.id.split("/")[1].startswith("Tx") and cm.group(2) not in by_number:
                    old = t.id
                    t.id = f"{paper}/T{cm.group(2)}"
                    doc.objects[t.id] = doc.objects.pop(old)
                    doc.order[doc.order.index(old)] = t.id
                    if stack and old in stack[-1].items:
                        stack[-1].items[stack[-1].items.index(old)] = t.id
                    for r in t.rows:
                        for c in r.cells:
                            c.id = c.id.replace(old + "/", t.id + "/")
                by_number.setdefault(cm.group(2), t)
                t.flags.append("caption-below")
                continue
            base = by_number.get(cm.group(2))
            if cm.group(3) and after_table is not None and not after_table.number and base is not None \
                    and base is not after_table and after_table.header == base.header:
                _join(doc, base, after_table, stack)              # "Table N (continued)" under its second block
                base.end = b
                after_table = base
                continue
            pending_caption = ("table", cm.group(2), bool(cm.group(3)), cm.group(4).strip(), a, b)
            continue
        if IMAGE.match(first) and "\n" not in block:
            flush_caption()
            pending_image = (a, b)
            after_table = None
            continue
        if cm and pending_image is not None:
            n_fig += 1
            gid = f"{paper}/G{cm.group(2)}"
            doc.objects[gid] = Figure(gid, paper, section_id(), pending_image[0], b, cm.group(2), cm.group(4).strip())
            attach(gid)
            pending_image = None
            continue
        flush_caption()
        if after_table is not None and all(NOTE.match(ln) for ln in block.split("\n")):
            at = a
            for ln in block.split("\n"):
                m = NOTE.match(ln)
                mark = m.group(1).strip("^)")
                nid = f"{after_table.id}/n{len(after_table.notes) + 1}"
                after_table.notes.append(Note(nid, mark, ln.strip()[len(m.group(1)):].strip(), at, at + len(ln)))
                at += len(ln) + 1
            after_table.end = b
            continue
        after_table = None
        if stack and stack[-1].title.lower().startswith(("references", "bibliography")):
            at = a
            for ln in block.split("\n"):
                m = re.match(r"\s*\[(\d+)\]\s*", ln)
                if m:
                    rid = f"{paper}/ref{m.group(1)}"
                    doc.objects[rid] = Para(rid, paper, section_id(), at, at + len(ln), ln, [], kind="reference")
                    stack[-1].items.append(rid)
                at += len(ln) + 1
            continue
        add_para(a, b, block)
    flush_caption()
    _ = last_table
    numbers = {t.number: t.id for t in doc.tables() if t.number}
    figs = {o.number: o.id for o in doc.objects.values() if isinstance(o, Figure)}
    for o in doc.objects.values():
        if isinstance(o, Para) and o.kind == "text":
            for kind, n in REF.findall(o.text):
                rid = (numbers if kind.lower().startswith("tab") else figs).get(n)
                if rid and rid not in o.refs:
                    o.refs.append(rid)
    return doc


def _join(doc: Doc, base: Table, more: Table, stack: list[Section]) -> None:
    """Append the rows of a continuation block to the table it continues (same header); ids go on counting."""
    keep = len(base.rows)
    base.spans += more.spans
    base.end = max(base.end, more.end)
    for r in more.rows:
        r.id = f"r{keep + int(r.id[1:])}"
        for i, c in enumerate(r.cells):
            c.id = f"{base.id}/{r.id}{'x' if r.broken else 'c'}{i + 1}"
    base.rows += more.rows
    base.flags += [f for f in more.flags if f not in base.flags and f != "caption-below"] + (["continued"] if "continued" not in base.flags else [])
    if more.id and more.id in doc.objects:               # the block had been taken for a table of its own
        del doc.objects[more.id]
        doc.order.remove(more.id)
        for s in doc.objects.values():
            if isinstance(s, Section) and more.id in s.items:
                s.items.remove(more.id)


def check(doc: Doc) -> list[str]:
    """Ids of objects whose recorded place does not hold their text (empty = every part points at itself)."""
    bad = []
    for oid, o in doc.objects.items():
        if isinstance(o, Table):
            for r in o.rows:
                for c in r.cells:
                    if doc.text[c.start:c.end] != c.raw or (c.value and doc.text[c.value.start:c.value.end].replace("−", "-") != c.value.shown):
                        bad.append(c.id)
            bad += [n.id for n in o.notes if o.notes and n.text not in doc.text[n.start:n.end]]
        elif isinstance(o, Para):
            if doc.text[o.start:o.end] != o.text or any(doc.text[v.start:v.end].replace("−", "-") != v.shown for v in o.numbers):
                bad.append(oid)
    return bad


def read_corpus(papers: dict[str, str]) -> dict[str, Doc]:
    return {pid: read_paper(pid, text) for pid, text in papers.items()}
