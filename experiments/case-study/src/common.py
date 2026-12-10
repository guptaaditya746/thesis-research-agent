"""Fonts, page furniture and small layout helpers shared by all parts of the printed case study.

Everything is black, white and grey: no part of a page needs colour to be read.
Fonts: STIX General (serif, body) and DejaVu Sans / Sans Mono (labels, ids). They are taken from the folder
`src/fonts/` when it exists, otherwise from the matplotlib package, which ships them.
"""
from __future__ import annotations

from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Table

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "out"
RUN_LABEL = "Case study H05"
NOTICE = "All papers and questions are synthetic (claude-haiku-5-5); they are not real publications."

FILES = {
    "Body": "STIXGeneral.ttf", "Body-Bold": "STIXGeneralBol.ttf", "Body-Italic": "STIXGeneralItalic.ttf",
    "Body-BoldItalic": "STIXGeneralBolIta.ttf", "Sans": "DejaVuSans.ttf", "Sans-Bold": "DejaVuSans-Bold.ttf",
    "Mono": "DejaVuSansMono.ttf", "Mono-Bold": "DejaVuSansMono-Bold.ttf",
}


def _font_dir() -> Path:
    local = HERE / "fonts"
    if (local / FILES["Body"]).exists():
        return local
    try:
        import matplotlib
    except ImportError as e:  # pragma: no cover - told to the user in plain words
        raise SystemExit("Fonts not found. Run with:  uv run --no-project --with reportlab --with pypdf --with pymupdf "
                         "--with matplotlib python experiments/case-study/src/build.py") from e
    return Path(matplotlib.__file__).parent / "mpl-data/fonts/ttf"


def register_fonts() -> None:
    if "Body" in pdfmetrics.getRegisteredFontNames():
        return
    d = _font_dir()
    for name, f in FILES.items():
        pdfmetrics.registerFont(TTFont(name, str(d / f)))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-Bold", italic="Body-Italic", boldItalic="Body-BoldItalic")
    pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans", boldItalic="Sans-Bold")
    pdfmetrics.registerFontFamily("Mono", normal="Mono", bold="Mono-Bold", italic="Mono", boldItalic="Mono-Bold")


register_fonts()
GREY, LIGHT, MID = colors.HexColor("#dcdcdc"), colors.HexColor("#efefef"), colors.HexColor("#9a9a9a")
PW, PH = A4
LM, RM, TM, BM = 20 * mm, 20 * mm, 21 * mm, 19 * mm
WIDTH = PW - LM - RM


def sw(text: str, font: str, size: float) -> float:
    return pdfmetrics.stringWidth(text, font, size)


def furniture(canvas, part: str, page: int, landscape: bool = False) -> None:
    """Running head and foot of a page. `page` is the page number in the combined case study."""
    w, h = (PH, PW) if landscape else (PW, PH)
    lm = 27 if landscape else LM
    canvas.saveState()
    canvas.setFillColor(colors.black)
    canvas.setStrokeColor(colors.black)
    canvas.setFont("Sans", 7)
    if not landscape:
        canvas.drawString(lm, h - 11.5 * mm, f"{RUN_LABEL}  ·  {part}".upper())
        canvas.setLineWidth(0.5)
        canvas.line(lm, h - 13.2 * mm, w - lm, h - 13.2 * mm)
    canvas.setFont("Body-Italic", 8)
    canvas.drawString(lm, 9.5 * mm if not landscape else 6.2 * mm, NOTICE)
    canvas.setFont("Body", 9.5)
    canvas.drawRightString(w - lm, 9.5 * mm if not landscape else 6.2 * mm, f"page {page}")
    canvas.restoreState()


# ---------------------------------------------------------------- platypus helpers (parts 0, 5, 6)
ST = {
    "p": ParagraphStyle("p", fontName="Body", fontSize=10.6, leading=14.2, spaceAfter=5),
    "small": ParagraphStyle("small", fontName="Body", fontSize=9.2, leading=12),
    "tiny": ParagraphStyle("tiny", fontName="Body", fontSize=8.3, leading=10.6),
    "h1": ParagraphStyle("h1", fontName="Body-Bold", fontSize=20, leading=24, spaceAfter=4),
    "sub": ParagraphStyle("sub", fontName="Body-Italic", fontSize=11.2, leading=14.5, spaceAfter=10),
    "h2": ParagraphStyle("h2", fontName="Body-Bold", fontSize=13.4, leading=16.5, spaceBefore=11, spaceAfter=5, keepWithNext=True),
    "h3": ParagraphStyle("h3", fontName="Body-Bold", fontSize=11, leading=14, spaceBefore=7, spaceAfter=3, keepWithNext=True),
    "cap": ParagraphStyle("cap", fontName="Body-Italic", fontSize=9.4, leading=12, spaceBefore=3, spaceAfter=9),
    "capk": ParagraphStyle("capk", fontName="Body-Italic", fontSize=9.4, leading=12, spaceBefore=6, spaceAfter=3, keepWithNext=True),
    "cell": ParagraphStyle("cell", fontName="Body", fontSize=9.2, leading=11.6),
    "cellb": ParagraphStyle("cellb", fontName="Body-Bold", fontSize=9.2, leading=11.6),
    "label": ParagraphStyle("label", fontName="Sans-Bold", fontSize=7.2, leading=9.4),
    "quote": ParagraphStyle("quote", fontName="Body", fontSize=10.2, leading=13.4),
}
ST["cellr"] = ParagraphStyle("cellr", parent=ST["cell"], alignment=TA_RIGHT)
ST["cellc"] = ParagraphStyle("cellc", parent=ST["cell"], alignment=TA_CENTER)
ST["cells"] = ParagraphStyle("cells", parent=ST["cell"], fontSize=8.4, leading=10.6)


def esc(s) -> str:
    return escape(str(s), quote=False)


def P(text: str, style: str = "p") -> Paragraph:
    return Paragraph(text, ST[style])


def mono(s: str, size: float = 7.6) -> str:
    return f'<font name="Mono" size="{size}">{esc(s)}</font>'


def grid(rows: list[list], widths: list[float], head: int = 1, align: dict | None = None, shade: list[int] | None = None,
         small: bool = False, repeat: bool = True) -> Table:
    """A plain ruled table. Cells are strings with Paragraph markup. `align`: column -> 'r' or 'c'."""
    align = align or {}
    body = "cells" if small else "cell"
    data = []
    for y, row in enumerate(rows):
        line = []
        for x, cell in enumerate(row):
            if isinstance(cell, Flowable) or isinstance(cell, list):
                line.append(cell)
                continue
            if y < head:
                st = ParagraphStyle("hd", parent=ST["cellb"], fontSize=ST[body].fontSize, leading=ST[body].leading,
                                    alignment={"r": TA_RIGHT, "c": TA_CENTER}.get(align.get(x), 0))
            else:
                st = ParagraphStyle("bd", parent=ST[body], alignment={"r": TA_RIGHT, "c": TA_CENTER}.get(align.get(x), 0))
            line.append(Paragraph(str(cell), st))
        data.append(line)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
             ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
             ("LINEABOVE", (0, 0), (-1, 0), 1.0, colors.black), ("LINEBELOW", (0, -1), (-1, -1), 1.0, colors.black),
             ("LINEBELOW", (0, 0), (-1, -2), 0.35, colors.black)]
    if head:
        style.append(("LINEBELOW", (0, head - 1), (-1, head - 1), 0.9, colors.black))
    for y in shade or []:
        style.append(("BACKGROUND", (0, y), (-1, y), LIGHT))
    return Table(data, colWidths=widths, style=style, hAlign="LEFT", repeatRows=head if repeat else 0, spaceAfter=3)


def boxed(flowables: list, width: float = WIDTH, bar: bool = True, fill=None, pad: float = 6) -> Table:
    """Content inside a thin frame; with `bar` a heavy rule on the left (used for verbatim answers)."""
    style = [("BOX", (0, 0), (-1, -1), 0.6, colors.black), ("TOPPADDING", (0, 0), (-1, -1), pad), ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
             ("LEFTPADDING", (0, 0), (-1, -1), pad + 3), ("RIGHTPADDING", (0, 0), (-1, -1), pad + 1)]
    if bar:
        style.append(("LINEBEFORE", (0, 0), (0, -1), 2.6, colors.black))
    if fill is not None:
        style.append(("BACKGROUND", (0, 0), (-1, -1), fill))
    return Table([[f] for f in flowables], colWidths=[width], style=style, hAlign="LEFT", spaceBefore=2, spaceAfter=7)


def hatch(canvas, x: float, y: float, w: float, h: float, step: float = 2.6, lw: float = 0.45, frame: bool = True) -> None:
    """Diagonal hatching inside a rectangle (a print-safe substitute for a second colour)."""
    canvas.saveState()
    p = canvas.beginPath()
    p.rect(x, y, w, h)
    canvas.clipPath(p, stroke=0, fill=0)
    canvas.setLineWidth(lw)
    t = -h
    while t < w:
        canvas.line(x + t, y, x + t + h, y + h)
        t += step
    canvas.restoreState()
    if frame:
        canvas.setLineWidth(0.5)
        canvas.rect(x, y, w, h, stroke=1, fill=0)


def portrait_doc(path: Path, part: str, first_page: int, story: list, title: str) -> int:
    """Build an A4 portrait document with the shared head and foot; returns its number of pages."""
    def page(canvas, doc):
        furniture(canvas, part, first_page + doc.page - 1)

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=LM, rightMargin=RM, topMargin=TM, bottomMargin=BM,
                            title=title, author="thesis-research-agent case study", subject=NOTICE)
    doc.build(story, onFirstPage=page, onLaterPages=page)
    return doc.page
