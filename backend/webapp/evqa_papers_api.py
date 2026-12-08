"""/api/evqa/papers: the Workbench's Papers tab and paper drawer. Read-only over the dataset's paper.md files.

    GET /api/evqa/papers/{domain}           the written papers of a domain: [{id, title}] (title = first "# " line)
    GET /api/evqa/papers/{domain}/{paper}   one paper: {id, title, text} (text = paper.md as it is)

Only data/dataset/<domain>/<paper>/paper.md is ever read (evqa.paths.paper_file, the file the QA system reads);
never data/seed, where the gold lives. A domain must be an identifier and a paper id a plain name (no dots, no
slashes); the resolved file must sit inside DATASET and outside SEED, else 404.
Mount with `app.include_router(router, prefix="/api")`.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from evqa import paths

PAPER_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]*$")

router = APIRouter(prefix="/evqa")


def _domain_root(domain: str) -> Path:
    if not domain.isidentifier():
        raise HTTPException(404, f"no papers for domain {domain!r}")
    root = paths.DATASET / domain
    if not root.is_dir():
        raise HTTPException(404, f"no papers for domain {domain!r}")
    return root


def _safe(file: Path) -> bool:
    """The file is a real paper.md inside DATASET and not inside SEED (also after following links)."""
    real = file.resolve()
    return (file.is_file() and real.name == "paper.md" and real.is_relative_to(paths.DATASET.resolve())
            and not real.is_relative_to(paths.SEED.resolve()))


def _title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


@router.get("/papers/{domain}")
def papers(domain: str) -> list[dict[str, Any]]:
    root = _domain_root(domain)
    out = []
    for d in sorted(root.iterdir(), key=lambda p: (len(p.name), p.name)):     # P1, P2, ..., P10
        f = d / "paper.md"
        if PAPER_ID.match(d.name) and _safe(f):
            out.append({"id": d.name, "title": _title(f.read_text(encoding="utf-8"), d.name)})
    return out


@router.get("/papers/{domain}/{paper}")
def paper(domain: str, paper: str) -> dict[str, Any]:
    _domain_root(domain)
    if not PAPER_ID.match(paper):
        raise HTTPException(404, f"no paper {paper!r}")
    f = paths.paper_file(domain, paper)
    if not _safe(f):
        raise HTTPException(404, f"no paper {paper!r}")
    text = f.read_text(encoding="utf-8")
    return {"id": paper, "title": _title(text, paper), "text": text}
