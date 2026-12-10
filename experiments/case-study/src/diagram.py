"""Drawing helpers for the architecture sheets (A4 landscape, black and white), ReportLab only.
Adapted from runs/case-study-old/src/diagram.py: serif body font, shared page foot with the case-study page number,
a figure caption, and three box kinds (code, model call, mixed).

Positions are given in a 1122 x 793 grid (A4 landscape at 96 per inch, origin top left, 1 unit = 0.2646 mm) and
scaled to points here. Text inside a box is wrapped by ReportLab; a box whose text does not fit prints a warning.
Markup in texts: <b>, <i>, <code>, <l>LABEL</l> (small bold label), paragraphs separated by "||".

What tells code from a model call without colour: a model box has a black title bar with white text and a heavy
frame; a code box has a grey title bar and a thin frame. The word CODE or HAIKU also stands in every title bar.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

import common

PW, PH = landscape(A4)
S = PW / 1122                       # grid unit -> point
GRAY, LIGHT, MID = colors.HexColor("#dcdcdc"), colors.HexColor("#efefef"), colors.HexColor("#7d7d7d")
KINDS = {            # kind -> (title bar fill, title bar text, frame width, legend label)
    "code": (GRAY, colors.black, 1.2, "CODE, NO MODEL"),
    "llm": (colors.black, colors.white, 2.2, "HAIKU CALL (claude-haiku-5-5)"),
    "nli": (MID, colors.white, 1.8, "SMALL LOCAL MODEL (MiniLM NLI), NOT AN LLM"),
    "off": (colors.white, colors.black, 0.8, "NOT RUN YET"),
}
WARNINGS: list[str] = []


def X(x):
    return x * S


def Y(y):
    return PH - y * S


def markup(t: str, size: float) -> str:
    t = re.sub(r"<l>(.*?)</l>", lambda m: f'<font name="Sans-Bold" size="{size * 0.74:.2f}">{m.group(1)}</font>', t)
    return re.sub(r"<code>(.*?)</code>", lambda m: f'<font name="Mono" size="{size * 0.84:.2f}">{m.group(1)}</font>', t)


def warn(msg: str) -> None:
    WARNINGS.append(msg)
    print("WARNING", msg)


class Sheet:
    def __init__(self, out: Path, part: str, page: int, sheet: str, title: str, sub: str, legend2: str = "",
                 kinds: tuple = ("code", "llm"), body: float = 10.4) -> None:
        self.out, self.cv, self.part, self.page, self.body = out, Canvas(str(out), pagesize=(PW, PH)), part, page, body
        self.cv.setTitle(title)
        self.cv.setAuthor("thesis-research-agent case study")
        self.text(36, 30, sheet, 8.0, bold=True, font="Sans")
        self.text(36, 58, title, 23, bold=True)
        self.para(36, 64, 548, sub, 11.2, 13.6)
        self.hline(96)
        x = 1086                                   # legend, top right
        for kind in reversed(kinds):
            fill, fg, lw, label = KINDS[kind]
            w = pdfmetrics.stringWidth(label, "Sans-Bold", 7.8 * S) / S + 14
            x -= w
            if kind == "off":
                self.cv.setDash(3 * S, 2 * S)
            self.rect(x, 22, w, 15, fill=fill, lw=lw)
            self.cv.setDash()
            self.text(x + 7, 33, label, 7.8, bold=True, color=fg, font="Sans")
            x -= 8
        self.text(1086, 52, "solid arrow: data flows  ·  dashed arrow: repair, retry or rejection", 9.6, right=True)
        if legend2:
            for i, line in enumerate(legend2.split("||")):
                self.text(1086, 66 + i * 13, line, 9.6, right=True)

    # --- primitives -------------------------------------------------------------------------------------------
    def text(self, x, y, s, size, bold=False, color=colors.black, right=False, center=False, font="Body"):
        self.cv.setFillColor(color)
        self.cv.setFont(font + ("-Bold" if bold else ""), size * S)
        (self.cv.drawRightString if right else self.cv.drawCentredString if center else self.cv.drawString)(X(x), Y(y), s)
        self.cv.setFillColor(colors.black)

    def rect(self, x, y, w, h, fill=colors.white, lw=1.2, stroke=1):
        self.cv.setLineWidth(lw * S)
        self.cv.setFillColor(fill)
        self.cv.rect(X(x), Y(y + h), w * S, h * S, stroke=stroke, fill=1)
        self.cv.setFillColor(colors.black)

    def hline(self, y, x1=36, x2=1086, lw=1.2):
        self.cv.setLineWidth(lw * S)
        self.cv.line(X(x1), Y(y), X(x2), Y(y))

    def para(self, x, y, w, t, size=10.4, lead=12.9, bold=False) -> float:
        """Draw wrapped text with its top at y; returns the y below it."""
        st = ParagraphStyle("p", fontName="Body-Bold" if bold else "Body", fontSize=size * S, leading=lead * S)
        p = Paragraph(markup(t, size * S), st)
        _, h = p.wrap(w * S, PH)
        p.drawOn(self.cv, X(x), Y(y) - h)
        return y + h / S

    # --- parts ------------------------------------------------------------------------------------------------
    def box(self, x, y, w, h, kind, tag, title, body, size=None, cols=1):
        """kind: 'code' (grey bar, thin frame), 'llm' (black bar, heavy frame), 'nli' (dark grey bar), 'off' (dashed)."""
        fill, fg, lw, _ = KINDS[kind]
        size = size or self.body
        if kind == "off":
            self.cv.setDash(3 * S, 2 * S)
        self.rect(x, y, w, h, lw=lw)
        self.rect(x, y, w, 17, fill=fill, lw=lw)
        self.cv.setDash()
        self.text(x + 8, y + 12, tag, 7.6, bold=True, color=fg, font="Sans")
        yy = self.para(x + 8, y + 21, w - 16, title, size=12.8, lead=15, bold=True) + 2
        paras = body.split("||")
        if cols == 1:
            for t in paras:
                yy = self.para(x + 8, yy, w - 16, t, size, size * 1.22) + 2.5
        else:
            cw, top, per = (w - 16 - 14 * (cols - 1)) / cols, yy, math.ceil(len(paras) / cols)
            ends = []
            for c in range(cols):
                yc = top
                for t in paras[c * per:(c + 1) * per]:
                    yc = self.para(x + 8 + c * (cw + 14), yc, cw, t, size, size * 1.22) + 2.5
                ends.append(yc)
            yy = max(ends)
        if yy > y + h - 1:
            warn(f"text overflows box '{title}' by {yy - (y + h):.1f} units")
        return yy

    def band(self, x, y, w, h, label):
        """A lightly framed stage band with a vertical label strip on its left."""
        self.cv.setDash(1.5 * S, 2.5 * S)
        self.rect(x, y, w, h, fill=colors.white, lw=0.8)
        self.cv.setDash()
        self.rect(x, y, 20, h, fill=colors.black, lw=0.8)
        self.cv.saveState()
        self.cv.translate(X(x + 14), Y(y + h / 2))
        self.cv.rotate(90)
        self.cv.setFillColor(colors.white)
        size = 8.2
        while pdfmetrics.stringWidth(label, "Sans-Bold", size * S) / S > h - 16:
            size -= 0.2
        self.cv.setFont("Sans-Bold", size * S)
        self.cv.drawCentredString(0, 0, label)
        self.cv.restoreState()

    def lab(self, x, y, s, size=7.6, bold=True, pad=3, center=False):
        w = pdfmetrics.stringWidth(s, "Sans-Bold" if bold else "Sans", size * S) / S
        if center:
            x -= w / 2
        self.rect(x - pad, y - size + 1, w + 2 * pad, size + 2, stroke=0)
        self.text(x, y, s, size, bold=bold, font="Sans")

    def arrow(self, pts, both=False, dashed=False, lw=1.3, head=True):
        self.cv.setLineWidth(lw * S)
        self.cv.setDash(5 * S, 3 * S) if dashed else self.cv.setDash()
        p = self.cv.beginPath()
        p.moveTo(X(pts[0][0]), Y(pts[0][1]))
        for x, y in pts[1:]:
            p.lineTo(X(x), Y(y))
        self.cv.drawPath(p, stroke=1, fill=0)
        self.cv.setDash()
        ends = ([(pts[-2], pts[-1])] if head else []) + ([(pts[1], pts[0])] if both else [])
        for (ax, ay), (bx, by) in ends:
            a, z = math.atan2(by - ay, bx - ax), 8
            h = self.cv.beginPath()
            h.moveTo(X(bx), Y(by))
            for o in (-0.4, 0.4):
                h.lineTo(X(bx - z * math.cos(a + o)), Y(by - z * math.sin(a + o)))
            h.close()
            self.cv.drawPath(h, stroke=0, fill=1)

    def wall(self, x, y1, y2):
        self.cv.setLineWidth(2.4 * S)
        self.cv.setDash(2 * S, 3 * S)
        self.cv.line(X(x), Y(y1), X(x), Y(y2))
        self.cv.setDash()

    def strip(self, y, h, head, body, size=10.6):
        self.rect(36, y, 1050, h, fill=LIGHT, stroke=0)
        self.rect(36, y, 5, h, fill=colors.black, stroke=0)
        self.text(50, y + 13, head, 7.6, bold=True, font="Sans")
        yy = self.para(50, y + 17, 1026, body, size, size * 1.24)
        if yy > y + h:
            warn(f"strip text overflows by {yy - (y + h):.1f} units")

    def foot(self, y, rows, size=9.2, caption=""):
        self.hline(y)
        yy = y + 5
        for head, body in rows:
            self.text(36, yy + 9, head, 7.4, bold=True, font="Sans")
            yy = self.para(96, yy, 990, body, size, size * 1.26) + 1.5
        if caption:
            yy = self.para(36, yy + 3, 1050, f"<i>{caption}</i>", 9.8, 12.4)
        if yy > 764:
            warn(f"footer of '{self.part}' ends at {yy:.0f}, below the page margin (764)")

    def save(self) -> int:
        common.furniture(self.cv, self.part, self.page, landscape=True)
        self.cv.showPage()
        self.cv.save()
        return 1
