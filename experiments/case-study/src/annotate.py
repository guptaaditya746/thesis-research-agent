"""Part 4: the user idea and its three papers, printed unaltered, with marks placed by code at exact characters.

The paper text comes from runs/kgbench/heldout_H05/public/papers/*.md and is not changed: Markdown signs are rendered
(headings, bold, italic, tables), nothing is added to or removed from the wording. Marks:
  - evidence spans     private/ledger.json: start and end character, verified (text slice == quote) in data.py
  - planned points     private/study.json propositions, located by word overlap (data.py, Data._plan)
  - measurements       private/study.json measurements, located as table cells (data.py, Data._cells)
  - questions          private/gold.json: which evidence each released question needs
Small numbered boxes in the text point to notes in the right margin. A mark never depends on colour.

Own small layout engine on a ReportLab canvas (line breaking with source offsets per word), because a mark has to
start and end at given characters and its margin note has to stand beside the right line.
Based on runs/case-study-old/src/annotated_grow50.py (same idea: marks by code at recorded characters).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from reportlab.lib import colors
from reportlab.pdfgen.canvas import Canvas

import common
from common import PH, PW, hatch, sw
from data import LETTER, PICKED, D

PART = "Part 4: The idea and its three papers"
TX, W = 52.0, 338.0                    # text column: left edge, width
MX = TX + W + 14                       # margin column
MW = PW - MX - 30
TOP, BOTTOM = PH - 58, 52
SIZE, LEAD = 9.6, 12.5
NSIZE, NLEAD = 8.0, 9.5                # margin notes
FONT = {(False, False): "Body", (True, False): "Body-Bold", (False, True): "Body-Italic", (True, True): "Body-BoldItalic"}
GROUP = {"Definition": "setup", "Distinction": "setup", "Assumption": "setup", "Motivation": "setup", "ResearchQuestion": "setup",
         "ResearchObjective": "setup", "Method": "setup", "Result": "finding", "Observation": "finding", "Example": "finding",
         "Interpretation": "reading", "Hypothesis": "reading", "Implication": "reading", "Contribution": "reading",
         "Limitation": "limit", "AttributedClaim": "cite"}
KIND_WORD = {"ResearchQuestion": "Research question", "AttributedClaim": "Claim about a cited paper"}
SHADE = colors.HexColor("#d9d9d9")


# ---------------------------------------------------------------- pieces and lines
@dataclass
class Piece:
    text: str
    font: str
    size: float
    a: int = -1                      # source characters [a, b) of the paper this piece prints
    b: int = -1
    glue: bool = False               # no line break (and no space) before this piece
    marker: dict | None = None
    w: float = 0.0
    x: float = 0.0


def tokenize(text: str, base: int = 0, size: float = SIZE, bold: bool = False, italic: bool = False) -> list[Piece]:
    """Words of a Markdown text with their source offsets. `**` and `*` switch the font and are not printed."""
    out, space = [], True
    for m in re.finditer(r"(\*\*)|(\*)|(\s+)|([^\s*]+)", text):
        if m.group(1):
            bold = not bold
        elif m.group(2):
            italic = not italic
        elif m.group(3):
            space = True
        else:
            out.append(Piece(m.group(4), FONT[(bold, italic)], size, base + m.start(), base + m.end(), glue=not space and bool(out)))
            space = False
    return out


def marker_width(mk: dict) -> float:
    return max(8.6, sw(str(mk["n"]), "Sans-Bold", 5.7) + 3.8)


def add_markers(pieces: list[Piece], markers: list[tuple[int, dict]]) -> None:
    for off, mk in sorted(markers, key=lambda t: t[0]):
        i = next((i for i, p in enumerate(pieces) if p.marker is None and p.b > off), None)
        if i is None:
            continue
        p = pieces[i]
        pieces.insert(i, Piece(str(mk["n"]), "Sans-Bold", 5.4, p.a, p.a, glue=p.glue, marker=mk))
        p.glue = True


def break_lines(pieces: list[Piece], width: float, size: float) -> list[list[list[Piece]]]:
    for p in pieces:
        p.w = marker_width(p.marker) + 1.6 if p.marker else sw(p.text, p.font, p.size)
    words: list[list[Piece]] = []
    for p in pieces:
        if p.glue and words:
            words[-1].append(p)
        else:
            words.append([p])
    space = sw(" ", "Body", size)
    lines, cur, curw = [], [], 0.0
    for wd in words:
        ww = sum(p.w for p in wd)
        if cur and curw + space + ww > width:
            lines.append(cur)
            cur, curw = [], 0.0
        curw += (space if cur else 0) + ww
        cur.append(wd)
    if cur:
        lines.append(cur)
    return lines


def place(line: list[list[Piece]], x0: float, width: float, size: float, justify: bool) -> None:
    space = sw(" ", "Body", size)
    natural = sum(p.w for wd in line for p in wd) + space * (len(line) - 1)
    gap = space
    if justify and len(line) > 1:
        extra = (width - natural) / (len(line) - 1)
        if 0 < extra < 2.6 * space:
            gap += extra
    x = x0
    for wd in line:
        for p in wd:
            p.x = x
            x += p.w
        x += gap


def draw_marker(c: Canvas, x: float, y: float, mk: dict) -> None:
    """The small numbered sign. Its shape tells the kind of mark (see the legend)."""
    w, h, shape = marker_width(mk), 7.7, mk["shape"]
    c.saveState()
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.5)
    fg = colors.black
    if shape == "finding":
        c.setFillColor(colors.black)
        c.rect(x, y - 1.3, w, h, stroke=1, fill=1)
        fg = colors.white
    elif shape == "reading":
        c.setFillColor(colors.white)
        c.roundRect(x, y - 1.3, w, h, 3.6, stroke=1, fill=1)
    elif shape == "limit":
        c.setLineWidth(1.5)
        c.setFillColor(colors.white)
        c.rect(x + 0.4, y - 0.9, w - 0.8, h - 0.8, stroke=1, fill=1)
    elif shape == "cite":
        c.setFillColor(colors.HexColor("#bdbdbd"))
        c.rect(x, y - 1.3, w, h, stroke=1, fill=1)
    elif shape == "evid":
        c.setLineWidth(0.9)
        c.line(x + 0.6, y - 1.2, x + w - 0.6, y - 1.2)
    else:                                                    # setup
        c.setFillColor(colors.white)
        c.rect(x, y - 1.3, w, h, stroke=1, fill=1)
    c.setFillColor(fg)
    c.setFont("Sans-Bold", 5.7)
    c.drawCentredString(x + w / 2, y + 0.45, str(mk["n"]))
    c.restoreState()


UNDER = {"heavy": (1.5, None, 2.7), "thin": (0.55, None, 2.2), "dot": (0.8, (0.9, 1.7), 2.3)}


def underline(c: Canvas, x0: float, x1: float, y: float, style: str) -> None:
    lw, dash, drop = UNDER[style]
    c.saveState()
    c.setLineWidth(lw)
    if dash:
        c.setDash(*dash)
    c.line(x0, y - drop, x1, y - drop)
    c.restoreState()


# ---------------------------------------------------------------- pages
@dataclass
class Page:
    ops: list = field(default_factory=list)          # callables(canvas), in drawing order
    sep_top: float = 0.0                             # top of the dotted line between text and margin notes
    notes: list = field(default_factory=list)        # (y of the line top, note)
    bars: list = field(default_factory=list)         # (y bottom, y top) of lines of a limitation


class Layout:
    def __init__(self) -> None:
        self.pages = [Page()]
        self.y = TOP

    @property
    def page(self) -> Page:
        return self.pages[-1]

    def new_page(self) -> None:
        self.pages.append(Page())
        self.y = TOP

    def need(self, h: float) -> None:
        if self.y - h < BOTTOM:
            self.new_page()

    def skip(self, h: float) -> None:
        self.y -= h

    # --- a paragraph: pieces with decorations (a, b, kind) in source characters
    def para(self, pieces: list[Piece], decos: list | None = None, x0: float = TX, width: float = W, size: float = SIZE,
             lead: float = LEAD, justify: bool = True, after: float = 4.6, keep: int = 2, ends: list[int] | None = None,
             measure: bool = False) -> float:
        decos, ends = decos or [], ends or []
        lines = break_lines(pieces, width, size)
        if measure:
            return len(lines) * lead + after
        words = [p for p in pieces if not p.marker]
        end_piece = {id(next((p for p in reversed(words) if p.a < e), None)) for e in ends}
        for i, line in enumerate(lines):
            self.need(lead * (min(keep, len(lines)) if i == 0 else 1))
            place(line, x0, width, size, justify and i < len(lines) - 1)
            y = self.y - size * 0.86                                  # baseline
            flat = [p for wd in line for p in wd]
            frags = []
            for a, b, kind in decos:
                cov = [p for p in flat if not p.marker and p.b > a and p.a < b]
                if cov:
                    frags.append((kind, cov[0].x, cov[-1].x + cov[-1].w))
            if any(k == "limit" for k, _, _ in frags):
                self.page.bars.append((self.y - lead, self.y))
            for p in flat:
                if p.marker:
                    self.page.notes.append((self.y, p.marker))
                    p.marker["page"] = len(self.pages)
            corners = [p.x + p.w for p in flat if id(p) in end_piece]

            def op(c, flat=flat, frags=frags, y=y, corners=corners, size=size):
                for kind, xa, xb in frags:
                    if kind == "shade":
                        c.setFillColor(SHADE)
                        c.rect(xa - 1.2, y - 2.9, xb - xa + 2.4, size + 2.3, stroke=0, fill=1)
                        c.setFillColor(colors.black)
                for p in flat:
                    if p.marker:
                        draw_marker(c, p.x, y, p.marker)
                    else:
                        c.setFont(p.font, p.size)
                        c.drawString(p.x, y, p.text)
                for kind, xa, xb in frags:
                    if kind in UNDER:
                        underline(c, xa, xb, y, kind)
                for x in corners:
                    c.setLineWidth(0.9)
                    c.line(x + 1.4, y + 5.6, x + 1.4, y - 1.6)
                    c.line(x + 1.4, y - 1.6, x - 1.6, y - 1.6)
            self.page.ops.append(op)
            self.y -= lead
        self.y -= after
        return 0.0

    def text(self, md: str, **kw) -> None:
        size = kw.get("size", SIZE)
        self.para(tokenize(md, size=size, bold=kw.pop("bold", False), italic=kw.pop("italic", False)), **kw)

    def rule(self, lw: float = 0.6, x0: float = TX, x1: float = TX + W) -> None:
        y = self.y
        self.page.ops.append(lambda c: (c.setLineWidth(lw), c.line(x0, y, x1, y)))

    def frame(self, y_top: float, y_bottom: float, x0: float = TX, width: float = W, bar: bool = True, fill=None) -> None:
        def op(c):
            if fill is not None:
                c.setFillColor(fill)
                c.rect(x0, y_bottom, width, y_top - y_bottom, stroke=0, fill=1)
                c.setFillColor(colors.black)
            c.setLineWidth(0.6)
            c.rect(x0, y_bottom, width, y_top - y_bottom, stroke=1, fill=0)
            if bar:
                c.setLineWidth(2.6)
                c.line(x0 + 1.3, y_bottom, x0 + 1.3, y_top)
        self.page.ops.insert(self._frame_at, op)

    def begin_frame(self) -> float:
        self._frame_at = len(self.page.ops)
        return self.y


# ---------------------------------------------------------------- marks of one paper
def marks_for(pid: str) -> dict:
    text = D.papers[pid]
    spans = []                                    # things that get a number: {"a","b","note lines","shape"}
    decos, ends = [], []
    # planned points
    for kid, loc in D.located.items():
        k = D.props[kid]
        if k["paper"] != pid:
            continue
        group = GROUP.get(k["type"], "setup")
        kind = KIND_WORD.get(k["type"], k["type"])
        if k["type"] == "AttributedClaim":
            line = f"**{kid}** Says what Paper {LETTER[k['attributes_to']]} found ({k['about']}); planned as {k['fidelity']}"
            decos.append((loc["start"], loc["end"], "shade"))
        else:
            line = f"**{kid}** {kind} · {k['status']}"
        if group == "limit":
            decos.append((loc["start"], loc["end"], "limit"))
        spans.append({"a": loc["start"], "shape": group, "lines": [line], "rank": 0, "ids": [kid]})
        ends.append(loc["end"])
    # evidence
    rows = {}
    for eid, e in D.evidence.items():
        if e["paper_id"] != pid:
            continue
        uses = D.uses.get(eid, [])
        need = [u for u in uses if u[1] in ("required", "qualification")]
        picked = any(u[0] in PICKED for u in need)
        style = "heavy" if picked else "thin" if need else "dot"
        parts = []
        for q, role, iid in sorted(uses, key=lambda u: (u[1] == "context", u[0])):
            s = f"{q} {iid}" if role == "required" else f"{q} qual." if role == "qualification" else f"{q} ctx"
            s = f"**{s}**" if q in PICKED and role != "context" else s
            if s not in parts:
                parts.append(s)
        line = f"**{eid}** → " + ", ".join(parts) if parts else f"**{eid}** (in the ledger, used by no released question)"
        own = next(p for p in D.passages[pid] if p["id"] == e["passage"])
        if own["kind"] == "row":
            line += " (table row)"
            rows[e["start"]] = {"style": style, "eid": eid, "line": line}
        else:
            decos.append((e["start"], e["end"], style))
        spans.append({"a": e["start"], "shape": "evid", "lines": [line], "rank": 1, "ids": [eid], "row": own["kind"] == "row"})
    # the other papers of the collection: their titles in the text and in the reference list
    refs_at = text.rfind("## References")
    for other, meta in D.meta.items():
        if other == pid:
            continue
        for m in re.finditer(re.escape(meta["title"]), text):
            decos.append((m.start(), m.end(), "shade"))
            if m.start() > refs_at >= 0:
                link = next((x for x in D.study["links"] if x["from"] == pid and x["to"] == other), None)
                if link:
                    spans.append({"a": m.start(), "shape": "cite", "rank": 0, "ids": [f"link:{other}"],
                                  "lines": [f"**Link** of the plan: this paper {link['kind']} Paper {LETTER[other]}"]})
    # one number per start character
    by_start: dict[int, dict] = {}
    for s in sorted(spans, key=lambda s: (s["a"], s["rank"])):
        m = by_start.setdefault(s["a"], {"shape": s["shape"], "lines": [], "ids": [], "a": s["a"]})
        m["lines"] += s["lines"]
        m["ids"] += s["ids"]
    markers = []
    for n, a in enumerate(sorted(by_start), 1):
        by_start[a]["n"] = n
        markers.append((a, by_start[a]))
    return {"markers": markers, "decos": decos, "ends": ends, "rows": rows,
            "cells": {c["start"]: (vid, c) for vid, c in D.cells.items() if c["paper"] == pid}}


# ---------------------------------------------------------------- tables
TSIZE, TLEAD = 8.8, 10.9


def keep_sizes(ps: list[Piece]) -> list[Piece]:
    """Print a size such as "(n = 30)" as one unbreakable piece."""
    out: list[Piece] = []
    for p in ps:
        if len(out) >= 2 and out[-1].text == "=" and out[-2].text == "(n":
            eq = out.pop()
            out[-1].text, out[-1].b = f"(n {eq.text} {p.text}", p.b
        else:
            out.append(p)
    return out


def table_layout(t: dict, marks: dict) -> dict:
    rows = [r for r in t["rows"] if not r["rule"]]
    ncol = len(rows[0]["cells"])
    nat = [max(sw(r["cells"][i]["text"], "Body-Bold" if y == 0 else "Body", TSIZE) for y, r in enumerate(rows)) + 12 for i in range(ncol)]
    has_cells = any(c["start"] in marks["cells"] for r in rows for c in r["cells"])
    if has_cells:
        nat = [nat[0]] + [max(n, 50) for n in nat[1:]]
    while sum(nat) > W:
        i = nat.index(max(nat))
        nat[i] *= 0.96
    if sum(nat) < W and not has_cells:
        nat = [n * W / sum(nat) for n in nat]
    out = []
    for y, r in enumerate(rows):
        cells = []
        for i, c in enumerate(r["cells"]):
            ps = keep_sizes(tokenize(c["text"], c["start"], TSIZE, bold=(y == 0)))
            if i == 0:
                add_markers(ps, [(a, mk) for a, mk in marks["markers"] if r["start"] <= a <= c["start"]])
            cells.append(break_lines(ps, nat[i] - 10 - (16 if c["start"] in marks["cells"] else 0), TSIZE))
        out.append({"row": r, "cells": cells, "h": max(len(x) for x in cells) * TLEAD + 5})
    return {"widths": nat, "rows": out, "h": sum(r["h"] for r in out) + 8}


def draw_table(L: Layout, lay: dict, marks: dict, note: str) -> None:
    L.need(lay["h"])
    total = sum(lay["widths"])
    L.rule(1.0, TX, TX + total)
    L.skip(1)
    for y, r in enumerate(lay["rows"]):
        top, x = L.y, TX
        ev = marks["rows"].get(r["row"]["start"])
        if y == 0 and note:
            L.page.notes.append((top, {"n": None, "shape": "none", "lines": [note]}))
        for i, lines in enumerate(r["cells"]):
            cell = r["row"]["cells"][i]
            wcol = lay["widths"][i]
            vid = marks["cells"].get(cell["start"])
            if vid:
                def box(c, x=x, top=top, wcol=wcol, h=r["h"], vid=vid[0]):
                    c.setFillColor(common.LIGHT)
                    c.setLineWidth(0.9)
                    c.rect(x + 1.2, top - h + 1.4, wcol - 2.4, h - 2.6, stroke=1, fill=1)
                    c.setFillColor(colors.black)
                    c.setFont("Mono", 5.2)
                    c.drawRightString(x + wcol - 3.4, top - 8.2, vid)
                L.page.ops.append(box)
            yy = top - 2.5
            for line in lines:
                place(line, x + 5, wcol - 10, TSIZE, False)
                base = yy - TSIZE * 0.86
                flat = [p for wd in line for p in wd]
                for p in flat:
                    if p.marker:
                        L.page.notes.append((top, p.marker))
                        p.marker["page"] = len(L.pages)

                def op(c, flat=flat, base=base):
                    for p in flat:
                        if p.marker:
                            draw_marker(c, p.x, base, p.marker)
                        else:
                            c.setFont(p.font, p.size)
                            c.drawString(p.x, base, p.text)
                L.page.ops.append(op)
                yy -= TLEAD
            x += wcol
        L.skip(r["h"])
        yb = L.y
        if ev:
            def frame_row(c, yb=yb, h=r["h"], st=ev["style"]):
                lw, dash, _ = UNDER[st]
                c.saveState()
                c.setLineWidth(lw + 0.3)
                if dash:
                    c.setDash(*dash)
                c.rect(TX + 1.2, yb + 1.6, total - 2.4, h - 3.0, stroke=1, fill=0)
                c.restoreState()
            L.page.ops.append(frame_row)
        if y == 0:
            L.rule(0.9, TX, TX + total)
        elif y < len(lay["rows"]) - 1:
            L.rule(0.3, TX, TX + total)
    L.rule(1.0, TX, TX + total)
    L.skip(8)


# ---------------------------------------------------------------- one paper
def paper(L: Layout, pid: str, where: dict) -> None:
    text, meta, marks = D.papers[pid], D.meta[pid], marks_for(pid)
    letter = LETTER[pid]
    n_k = sum(1 for k in D.props.values() if k["paper"] == pid)
    n_v = len(marks["cells"])
    n_e = sum(1 for e in D.evidence.values() if e["paper_id"] == pid)
    cites = ", ".join(f"Paper {LETTER[c]}" for c in meta.get("cites", [])) or "no other paper"
    L.new_page()
    top = L.begin_frame()
    L.skip(6)
    L.text(f"**PAPER {letter}**  ·  file public/papers/paper_{letter.lower()}.md  ·  {len(text):,} characters  ·  year {meta['year']}",
           x0=TX + 9, width=W + MW + 14 - 18, size=9.4, lead=12, after=1.5, justify=False)
    L.text(f"**Role in the plan:** {meta['role']}. **Cites:** {cites}. **Planned for this paper** (study.json): {n_k} knowledge "
           f"points, {n_v} measurements. **Ledger:** {n_e} evidence spans, all verified. The text below is the paper as "
           "generated; nothing in its wording is changed.",
           x0=TX + 9, width=W + MW + 14 - 18, size=9.4, lead=12, after=3, justify=False)
    L.frame(top, L.y, width=W + MW + 14, fill=common.LIGHT)
    L.page.sep_top = L.y - 6
    L.skip(12)

    tables = {t["block"]["start"]: t for t in D.tables[pid]}
    blocks = []
    for m in re.finditer(r"(?:[^\n]|\n(?![ \t]*\n))+", text):
        raw = m.group()
        a = m.start() + len(raw) - len(raw.lstrip())
        blocks.append((a, a + len(raw.strip()), raw.strip()))
    refs_at = text.rfind("## References")

    printed: list[str] = []                    # every word that is drawn, to compare with the source afterwards
    expected: list[str] = []

    def decos_in(a, b):
        return [d for d in marks["decos"] if d[1] > a and d[0] < b]

    def markers_in(a, b):
        return [(o, mk) for o, mk in marks["markers"] if a <= o < b]

    for i, (a, b, raw) in enumerate(blocks):
        if a in tables:
            t = tables[a]
            sid = next((s for s in D.study["tables"] if s["paper"] == pid and text[:a].rstrip().endswith(s["caption"])), None)
            vids = sorted((v for v, c in D.cells.items() if c["paper"] == pid and c["table"] == t["number"]), key=lambda v: int(v[1:]))
            note = (f"Descriptive table **{sid['id']}** of the plan ({sid['kind']}), printed by code as written." if sid else
                    f"Boxed grey cells: measurements **{vids[0]}** to **{vids[-1]}** of the plan, printed by code." if vids else "")
            lay = table_layout(t, marks)
            printed += [p.text for r in lay["rows"] for cell in r["cells"] for line in cell for wd in line for p in wd if not p.marker]
            expected += [c["text"] for r in t["rows"] if not r["rule"] for c in r["cells"]]
            draw_table(L, lay, marks, note)
            continue
        head = re.match(r"(#{1,6})\s+", raw)
        if head:
            level = len(head.group(1))
            size, lead, before = {1: (15.5, 19, 0), 2: (11.8, 15, 8)}.get(level, (10.2, 13.5, 5))
            L.need(before + lead + 2 * LEAD)
            L.skip(before)
            hp = tokenize(raw[head.end():], a + head.end(), size, bold=True, italic=(level >= 3))
            printed += [p.text for p in hp]
            expected.append(raw[head.end():])
            L.para(hp, size=size, lead=lead, justify=False, after=3.5 if level > 1 else 7)
            continue
        pieces = tokenize(raw, a)
        printed += [p.text for p in pieces]
        expected.append(raw)
        add_markers(pieces, markers_in(a, b))
        if i + 1 < len(blocks) and blocks[i + 1][0] in tables:                 # a caption stays with its table
            h = L.para(list(pieces), measure=True)
            L.need(h + table_layout(tables[blocks[i + 1][0]], marks)["h"])
        small = refs_at >= 0 and a > refs_at
        L.para(pieces, decos_in(a, b), ends=[e for e in marks["ends"] if a < e <= b], justify=not small)

    def squeeze(parts):
        return re.sub(r"[\s*]+", "", "".join(parts))
    if squeeze(printed) != squeeze(expected) or any(p.a >= 0 and text[p.a:p.b] != p.text for p in pieces):
        where.setdefault("problems", []).append(f"Paper {letter}: the printed words differ from the source file")
    where["chars"] = where.get("chars", 0) + len(squeeze(printed))
    body = re.sub(r"(?m)^#+\s+|^\|[\s|:-]+\|$|\|", "", text)
    if squeeze([body]) != squeeze(printed):
        where.setdefault("problems", []).append(f"Paper {letter}: printed text and whole file differ after removing Markdown signs")
    shown = {mk["n"] for _, mk in marks["markers"] if "page" in mk}
    missing = [mk for _, mk in marks["markers"] if mk["n"] not in shown]
    for mk in missing:
        where.setdefault("problems", []).append(f"Paper {letter}: marker {mk['n']} ({', '.join(mk['ids'])}) was not placed")
    for _, mk in marks["markers"]:
        for x in mk["ids"]:
            where[x] = (letter, mk["n"], mk.get("page"))
    for vid, c in D.cells.items():
        if c["paper"] == pid:
            where[vid] = (letter, f"Table {c['table']}", None)
    where.setdefault("markers", {})[pid] = len(marks["markers"])


# ---------------------------------------------------------------- the first page: idea, plan, legend
def legend_row(L: Layout, sample, text: str) -> None:
    h = L.para(tokenize(text, size=9.3), x0=TX + 62, width=W + MW + 14 - 62, size=9.3, lead=11.8, after=3.2, measure=True)
    L.need(h)
    y = L.y - 9.3 * 0.86
    L.page.ops.append(lambda c: sample(c, TX + 4, y))
    L.para(tokenize(text, size=9.3), x0=TX + 62, width=W + MW + 14 - 62, size=9.3, lead=11.8, after=3.2, justify=False)


def intro(L: Layout) -> None:
    full = W + MW + 14
    c = D.manifest["counts"]
    L.text("Part 4. The user idea and its three papers", size=19, lead=23, bold=True, justify=False, after=2, width=full)
    L.text(f"Collection heldout_H05, made by paperfactory.kgbench with claude-haiku-5-5. Status: {D.manifest['status']}. "
           "Audit: 8 of 8 checks pass. The papers and questions are synthetic.", size=10.4, lead=13.6, italic=True,
           justify=False, after=8, width=full)

    L.text("1. The idea the user typed", size=12.6, lead=15.5, bold=True, justify=False, after=3, width=full)
    top = L.begin_frame()
    L.skip(6)
    L.text(D.idea, x0=TX + 10, width=full - 20, size=10.6, lead=14, after=3, justify=False)
    L.frame(top, L.y, width=full)
    L.skip(7)
    L.text("This text is all the generator was given, with the number of papers (3). No options were set.",
           size=10.2, lead=13.4, justify=False, after=7, width=full)

    L.text("2. What the generator planned from it", size=12.6, lead=15.5, bold=True, justify=False, after=3, width=full)
    for pid, meta in D.meta.items():
        cites = ", ".join(LETTER[x] for x in meta.get("cites", []))
        L.text(f"**Paper {LETTER[pid]}** ({meta['year']}). *{meta['title']}*. It {meta['role']}."
               + (f" Cites {cites}." if cites else " Cites no other paper."), size=10.2, lead=13.2, justify=False, after=2.4, width=full)
    links = "; ".join(f"{LETTER[x['from']]} {x['kind']} {LETTER[x['to']]}" for x in D.study["links"])
    L.text(f"Links between papers in the plan: {links}. In total the plan (study.json) holds "
           f"{len(D.props)} knowledge points, {c['measurements']} measurements and {c['descriptive_tables']} descriptive tables. "
           f"From the finished papers the generator released {c['questions_kept']} questions. The ledger holds "
           f"{D.n_evidence} evidence spans for their answer keys.", size=10.2, lead=13.2, justify=False, after=7, width=full)

    L.text("3. How to read the marks", size=12.6, lead=15.5, bold=True, justify=False, after=3, width=full)
    L.text("A small numbered sign stands where a mark starts. The note with the same number in the right margin says what "
           "starts there. The shape of the sign tells the kind. No mark needs colour.", size=10.2, lead=13.2, justify=False,
           after=5, width=full)

    def sign(shape, n=7):
        return lambda cv, x, y: draw_marker(cv, x + 18, y, {"n": n, "shape": shape})

    def line(style):
        def f(cv, x, y):
            cv.setFont("Body", 9.3)
            cv.drawString(x + 6, y, "evidence")
            underline(cv, x + 6, x + 6 + sw("evidence", "Body", 9.3), y, style)
        return f

    def corner(cv, x, y):
        cv.setFont("Body", 9.3)
        cv.drawString(x + 10, y, "ends.")
        xx = x + 10 + sw("ends.", "Body", 9.3)
        cv.setLineWidth(0.9)
        cv.line(xx + 1.4, y + 5.6, xx + 1.4, y - 1.6)
        cv.line(xx + 1.4, y - 1.6, xx - 1.6, y - 1.6)

    def shade(cv, x, y):
        cv.setFillColor(SHADE)
        cv.rect(x + 2, y - 2.9, 34, 11.9, stroke=0, fill=1)
        cv.setFillColor(colors.black)
        draw_marker(cv, x + 40, y, {"n": 7, "shape": "cite"})

    def bar(cv, x, y):
        hatch(cv, x + 6, y - 4, 5, 14)
        draw_marker(cv, x + 18, y, {"n": 7, "shape": "limit"})

    def cell(cv, x, y):
        cv.setFillColor(common.LIGHT)
        cv.setLineWidth(0.9)
        cv.rect(x + 2, y - 3.6, 46, 12.6, stroke=1, fill=1)
        cv.setFillColor(colors.black)
        cv.setFont("Body", 8.8)
        cv.drawString(x + 6, y, "83.3")
        cv.setFont("Mono", 5.2)
        cv.drawRightString(x + 45, y + 3, "V10")

    L.text("FROM THE PLAN (private/study.json)", size=7.4, lead=10, justify=False, after=2, width=full, bold=True)
    legend_row(L, sign("setup"), "**Set-up point:** a definition, distinction, assumption, motivation, research question or "
               "method step that the plan holds for this paper.")
    legend_row(L, sign("finding"), "**Finding:** a result, observation or example of the plan.")
    legend_row(L, sign("reading"), "**Reading:** an interpretation, hypothesis or implication of the plan. Its note gives the "
               "status, for example *inferred* or *hypothesised*.")
    legend_row(L, bar, "**Limitation** of the plan. A hatched bar in the left margin runs along its lines.")
    legend_row(L, shade, "**Cross-paper citation.** Grey shading: the title of another paper of the collection, or a planned "
               "statement about what that paper found. The note names the cited paper and point.")
    legend_row(L, corner, "The corner shows where a planned point ends. It starts at its numbered sign.")
    legend_row(L, cell, "**Measurement.** A boxed grey table cell holds a planned measurement; its id (V..) stands in the "
               "corner. Code printed the tables from the plan; the writer model did not type these numbers.")
    L.skip(3)
    L.text("FROM THE ANSWER KEYS (private/ledger.json, private/gold.json)", size=7.4, lead=10, justify=False, after=2, width=full, bold=True)
    legend_row(L, line("heavy"), "**Evidence for one of the four questions of Part 5** (" + ", ".join(PICKED) + "): heavy "
               "underline, from the first to the last character the ledger records.")
    legend_row(L, line("thin"), "**Evidence for another released question** (a required point or an essential qualification): "
               "thin underline.")
    legend_row(L, line("dot"), "**Evidence used only as optional context:** dotted underline. A table row that is evidence "
               "has a frame of the same kind of line around the whole row.")
    legend_row(L, sign("evid", 12), "An evidence span that starts where no planned point starts has an underlined number. "
               "In a note, “E027 → Q06 AP2” means: evidence E027 is needed for required point AP2 of question Q06; "
               "“qual.” is an essential qualification, “ctx” optional context.")

    L.skip(3)
    ok = D.checks["ledger evidence spans: quote == text slice"]
    L.text(f"**Check.** For all {D.n_evidence} evidence spans code compared the text between the recorded characters with the "
           f"recorded quote: {ok} of {D.n_evidence} are equal, {D.n_evidence - ok} mismatches. How each kind of mark was placed "
           "is explained on the last page of this part, with Table 4.1.", size=10.2, lead=13.2, justify=False, after=3, width=full)


def appendix(L: Layout, where: dict) -> None:
    full = W + MW + 14
    L.new_page()
    L.text("4. How the marks were placed, and how sure they are", size=12.6, lead=15.5, bold=True, justify=False, after=3, width=full)
    scores = sorted(v["score"] for v in D.located.values())
    exact = sum(1 for s in scores if s >= 0.999)
    items = [
        f"**Paper text.** Each file has the hash the ledger records ({len(D.papers)} of {len(D.papers)}). The wording is printed "
        "unchanged. Markdown signs for headings, bold, italic and tables are rendered, not printed.",
        f"**Evidence spans (E).** The ledger gives the start and end character. Code compared the text between them with the "
        f"recorded quote: **{D.checks['ledger evidence spans: quote == text slice']} of {D.n_evidence} are equal, "
        f"{D.n_evidence - D.checks['ledger evidence spans: quote == text slice']} mismatches.**",
        f"**Measurements (V).** Code looked for the table cell in the row of the measured thing and the column of its "
        f"context, with the planned value: {len(D.cells)} of {len(D.study['measurements'])} found.",
        f"**Planned points (K).** The generator keeps no position for a planned point, because the questions are written "
        f"from the finished papers. Code therefore marks the one to three neighbouring sentences that hold the largest "
        f"share of the planned statement's words, if that share is at least {D.MIN_OVERLAP:.0%}. {len(D.located)} of "
        f"{len(D.props)} points were placed; for {exact} every word was found; the lowest share is {scores[0]:.0%}. "
        "**These are the only marks that rest on a rule of thumb.** Table 4.1 below lists them.",
    ]
    for it in items:
        L.text(it, size=10.2, lead=13.2, justify=False, after=3.2, width=full)
    L.skip(8)
    L.text("Table 4.1. Where each planned point was found", size=12.6, lead=15.5, bold=True, justify=False, after=3, width=full)
    L.text("One line per knowledge point of the plan: id, kind and status from study.json; the paper and the numbered sign "
           "where it is marked; the share of the planned statement's words found in the marked sentences. A share below "
           "100 % means the writer model rephrased the point or spread it over more sentences.", size=10, lead=13,
           justify=False, after=6, width=full)
    ids = list(D.props)
    cols, per = 2, -(-len(ids) // 2)
    cw = full / cols
    y0 = L.y
    head = [("Point", 0), ("Kind, status", 30), ("Paper, sign", 176)]

    def draw(c):
        for ci in range(cols):
            x = TX + ci * cw
            c.setFont("Body-Bold", 8.4)
            for label, dx in head:
                c.drawString(x + dx, y0 - 9, label)
            c.drawRightString(x + cw - 14, y0 - 9, "Share")
            c.setLineWidth(0.8)
            c.line(x, y0 - 12.5, x + cw - 12, y0 - 12.5)
            for ri, kid in enumerate(ids[ci * per:(ci + 1) * per]):
                k, loc = D.props[kid], D.located.get(kid)
                y = y0 - 23 - ri * 10.6
                c.setFont("Mono", 6.9)
                c.drawString(x, y, kid)
                c.setFont("Body", 8.4)
                c.drawString(x + 30, y, f"{KIND_WORD.get(k['type'], k['type'])}, {k['status']}")
                w = where.get(kid)
                c.drawString(x + 176, y, f"{w[0]} {w[1]}" if w else "not placed")
                c.drawRightString(x + cw - 14, y, f"{loc['score']:.0%}" if loc else "")
                if ri % 5 == 4:
                    c.setLineWidth(0.25)
                    c.line(x, y - 3.2, x + cw - 12, y - 3.2)
    L.page.ops.append(draw)
    L.skip(23 + per * 10.6 + 8)
    L.text("“A 12” means: Paper A, sign 12. Kind and status are the words of the plan.", size=9.2, lead=12, italic=True,
           justify=False, after=4, width=full)


# ---------------------------------------------------------------- notes, bars, output
def note_lines(note: dict) -> list:
    out = []
    for ln in note["lines"]:
        out += break_lines(tokenize(ln, size=NSIZE), MW - (14 if note["n"] is not None else 0), NSIZE)
    return out


def finish_page(c: Canvas, page: Page) -> None:
    # hatched bars: merge the lines of one limitation
    bars = sorted(page.bars)
    merged = []
    for lo, hi in bars:
        if merged and lo <= merged[-1][1] + 0.5:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    for lo, hi in merged:
        hatch(c, TX - 10.5, lo + 2.2, 5, hi - lo - 1.6)
    # margin notes: beside their line, pushed down when they would overlap, pushed back up at the page foot
    notes = []
    for y, note in sorted(page.notes, key=lambda t: -t[0]):
        lines = note_lines(note)
        notes.append({"y": y, "note": note, "lines": lines, "h": len(lines) * NLEAD + 1.5})
    cursor = TOP + 4
    for n in notes:
        n["top"] = min(n["y"] + 0.5, cursor)
        cursor = n["top"] - n["h"] - 1.6
    limit = BOTTOM - 6
    for n in reversed(notes):
        if n["top"] - n["h"] < limit:
            n["top"] = limit + n["h"]
        limit = n["top"] + 1.6
    if notes and notes[0]["top"] > TOP + 8:
        page.crowded = True
    if notes:
        c.setLineWidth(0.3)
        c.setDash(1, 2)
        c.line(MX - 6, BOTTOM - 6, MX - 6, page.sep_top or TOP + 4)
        c.setDash()
    for n in notes:
        note, y = n["note"], n["top"] - NSIZE * 0.86
        x0 = MX
        if note["n"] is not None:
            draw_marker(c, MX, y, note)
            x0 = MX + 14
        for line in n["lines"]:
            place(line, x0, MW, NSIZE, False)
            for wd in line:
                for p in wd:
                    c.setFont(p.font, p.size)
                    c.drawString(p.x, y, p.text)
            y -= NLEAD


def check_glyphs() -> list[str]:
    """Characters of the papers that the body font cannot print (none expected)."""
    from reportlab.pdfbase import pdfmetrics
    have = pdfmetrics.getFont("Body").face.charToGlyph
    return sorted({ch for text in D.papers.values() for ch in text if not ch.isspace() and ord(ch) not in have})


def build(out: Path, first_page: int, ctx: dict) -> int:
    L = Layout()
    where: dict = {}
    intro(L)
    for pid in D.papers:
        paper(L, pid, where)
    appendix(L, where)
    c = Canvas(str(out), pagesize=(PW, PH))
    c.setTitle("Case study H05, part 4: the idea and its three papers")
    c.setAuthor("thesis-research-agent case study")
    for i, page in enumerate(L.pages):
        common.furniture(c, PART, first_page + i)
        for op in page.ops:
            op(c)
        finish_page(c, page)
        c.showPage()
    c.save()
    ctx["where"] = {k: (v[0], v[1], first_page + v[2] - 1 if v[2] else None) for k, v in where.items() if isinstance(v, tuple)}
    problems = list(where.get("problems", []))
    glyphs = check_glyphs()
    if glyphs:
        problems.append("characters without a glyph in the body font: " + " ".join(glyphs))
    problems += [f"page {first_page + i} of Part 4: the margin notes do not fit" for i, pg in enumerate(L.pages) if getattr(pg, "crowded", False)]
    ctx.setdefault("problems", []).extend(problems)
    ctx.setdefault("checks", {})["numbered signs drawn in the three papers"] = sum(where.get("markers", {}).values())
    ctx["checks"]["printed characters of the three papers equal to the source files (Markdown signs and spaces aside)"] = where.get("chars", 0)
    return len(L.pages)
