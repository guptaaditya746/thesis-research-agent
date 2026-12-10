"""Part 0: one page with the title, what the case study is, the contents with page numbers, and how to read it."""
from __future__ import annotations

from pathlib import Path

from reportlab.platypus import Spacer

from common import WIDTH, P, boxed, grid, mono, portrait_doc
from data import D

PART = "Cover and contents"


def build(out: Path, first_page: int, ctx: dict) -> int:
    pages = ctx.get("pages")
    rows = [["Part", "What it shows", "File in experiments/case-study/out/", "Pages"]]
    page = 1
    for i, (name, title) in enumerate(ctx["parts"]):
        n = pages[i] if pages else 0
        span = "–" if not pages else str(page) if n == 1 else f"{page}–{page + n - 1}"
        rows.append([str(i), title, mono(name), span])
        page += n
    total = sum(pages) if pages else 0
    c = D.manifest["counts"]
    story = [
        Spacer(1, 26),
        P("Case study H05", "h1"),
        P("From one research idea to three papers, twenty questions, two answering systems and their scores", "sub"),
        P("Thesis project <i>thesis-research-agent</i>. Data of 9 and 10 December 2026. Printed in black and white: no mark, "
          "figure or table needs colour to be read.", "small"),
        Spacer(1, 12),
        P("What this is", "h2"),
        P("One worked example, followed from start to end. A user types a research idea of two sentences. A generator turns it "
          f"into three made-up papers that cite each other, {c['questions_kept']} questions and a private answer key. Two systems "
          "answer the questions from the papers: <b>N</b>, the evidence-based system built in this thesis, and <b>PaperQA2</b>, "
          "an existing system. A scorer compares the answers with the key, stage by stage."),
        P("The case study shows how each of these steps works and what came out. It is not a performance claim: Part 6 states "
          "the known limits of the scores plainly."),
        P("Contents", "h2"),
        grid(rows, [30, 214, 190, WIDTH - 434], align={0: "c", 3: "r"}),
        P(f"All parts together, in this order: {mono('case-study-H05.pdf')}"
          + (f", {total} pages. Page numbers run through the whole case study." if pages else "."), "cap"),
        P("How to read it", "h2"),
        P("<b>Parts 1 to 3</b> are one-page figures in landscape. A box with a black title bar and a heavy frame is a call to the "
          "language model (Haiku). A box with a grey title bar is ordinary code without a model. "
          "<b>Part 4</b> prints the three papers word for word. Small numbered signs, underlines, grey shading and hatched bars "
          "show what the generator planned at that place and which sentences the answer key relies on; a legend comes first. "
          "<b>Part 5</b> follows four questions from the key to the score and points back to the signs of Part 4. "
          "<b>Part 6</b> gives the results for all questions and the limits."),
        Spacer(1, 6),
        boxed([P("<b>Everything here is synthetic.</b> The papers, their authors’ findings, the numbers in their tables and the "
                 "questions were generated with claude-haiku-5-5 for benchmark research. They are not real publications and "
                 "state nothing about real studies. Texts in framed boxes (the idea, the papers, the answers, the answer key) "
                 "are printed unchanged from the recorded files.", "small")], pad=5),
        P("Rebuild: see experiments/case-study/README.md (one command). Sources: runs/kgbench/heldout_H05 (collection), "
          "runs/kgbench/heldout_eval (answers and scores), runs/kgbench/heldout_summary.md, docs/prism-kgbench-problem.md.", "tiny"),
    ]
    return portrait_doc(out, PART, first_page, story, "Case study H05: cover and contents")
