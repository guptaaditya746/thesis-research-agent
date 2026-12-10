"""Build the printed case study: seven PDFs and one combined PDF, all black and white, A4.

    uv run --no-project --with reportlab --with pypdf --with pymupdf --with matplotlib \
        python experiments/case-study/src/build.py [--png DIR] [--only 4,5]

Reads runs/kgbench/heldout_H05 and runs/kgbench/heldout_eval (read only), writes experiments/case-study/out/.
Page numbers run through the whole case study, so every part is built twice: first to count pages, then for good.
--png DIR also renders every page of the combined PDF to DIR/page-NN.png (for checking the layout by eye).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import annotate  # noqa: E402
import arch_evaluation  # noqa: E402
import arch_generation  # noqa: E402
import arch_system  # noqa: E402
import cover  # noqa: E402
import diagram  # noqa: E402
import questions  # noqa: E402
import report  # noqa: E402
from common import OUT  # noqa: E402
from data import D  # noqa: E402

PARTS = [            # (file, module, title for the contents page)
    ("0-cover-and-contents.pdf", cover, "Cover and contents"),
    ("1-architecture-data-generation.pdf", arch_generation, "Architecture of data generation (kgbench, five stages)"),
    ("2-architecture-system-N.pdf", arch_system, "Architecture of the evidence-based system N"),
    ("3-architecture-evaluation.pdf", arch_evaluation, "Architecture of the evaluation"),
    ("4-idea-and-three-papers.pdf", annotate, "The user idea and its three papers, with marks"),
    ("5-four-questions.pdf", questions, "Four questions: gold, both answers, scores"),
    ("6-evaluation-report.pdf", report, "Evaluation report and known limits"),
]
COMBINED = "case-study-H05.pdf"


def run(ctx: dict) -> list[int]:
    """Build every part once; a part gets the case-study page number of its first page."""
    counts, page = [], 1
    for i, (name, module, _) in enumerate(PARTS):
        ctx.setdefault("first", {})[i] = page
        n = module.build(OUT / name, page, ctx)
        counts.append(n)
        page += n
    return counts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", default="")
    ap.add_argument("--only", default="", help="with --png: render only these parts, e.g. 4,5 (all parts are always built)")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    ctx: dict = {"parts": [(n, t) for n, _, t in PARTS]}
    ctx["pages"] = run(ctx)                            # pass 1: count pages (the cover has no page numbers yet)
    for _ in range(3):                                 # pass 2: final numbers; repeat if a count moved
        diagram.WARNINGS.clear()
        ctx["problems"] = []
        counts = run(ctx)
        if counts == ctx["pages"]:
            break
        ctx["pages"] = counts
    else:
        raise SystemExit("page counts did not settle")

    from pypdf import PdfWriter
    w = PdfWriter()
    for name, _, _ in PARTS:
        w.append(str(OUT / name))
    w.add_metadata({"/Title": "Case study H05: generation, system N, evaluation", "/Author": "thesis-research-agent case study"})
    with open(OUT / COMBINED, "wb") as f:
        w.write(f)

    print()
    total = 0
    for (name, _, _), n in zip(PARTS, ctx["pages"], strict=True):
        print(f"{n:3d} page(s)  {name}   (case-study pages {total + 1}-{total + n})")
        total += n
    print(f"{total:3d} page(s)  {COMBINED}")
    print("\nChecks (every drawn position is verified against the recorded quote):")
    for k, v in D.checks.items():
        print(f"  {v:4d}  {k}")
    for k, v in ctx.get("checks", {}).items():
        print(f"  {v:4d}  {k}")
    print("  offset mismatches and other problems:", "; ".join(D.problems + ctx.get("problems", [])) or "none")
    if diagram.WARNINGS:
        print("  layout warnings:", "; ".join(diagram.WARNINGS))

    if a.png:
        import fitz
        dest = Path(a.png)
        dest.mkdir(parents=True, exist_ok=True)
        for old in dest.glob("page-*.png"):
            old.unlink()
        doc = fitz.open(str(OUT / COMBINED))
        wanted = None
        if a.only:
            wanted = set()
            for i in (int(x) for x in a.only.split(",")):
                wanted |= set(range(ctx["first"][i], ctx["first"][i] + ctx["pages"][i]))
        for i, pg in enumerate(doc, 1):
            if wanted is None or i in wanted:
                pg.get_pixmap(dpi=110, colorspace=fitz.csGRAY).save(str(dest / f"page-{i:02d}.png"))
        print("rendered PNGs (grey scale) to", dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
