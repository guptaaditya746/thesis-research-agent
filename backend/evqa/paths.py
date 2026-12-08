"""Folder locations of evqa. The pipeline steps (spec, find, extract, answer) may never open SEED (seed wall test)."""
from __future__ import annotations

import os
from pathlib import Path

from repo_paths import DATA as _REPO_DATA, REPO

# EVQA_DATA: another data folder (seed + dataset) for a run, e.g. the frozen guard fixture under backend/evqa/guard/
# (docs/design/evqa-protocol.md, rule 5 and "Cleanup (8 Dec)"). Unset: the data submodule.
DATA = Path(os.environ["EVQA_DATA"]).resolve() if os.environ.get("EVQA_DATA") else _REPO_DATA

BACKEND_EVQA = Path(__file__).resolve().parent
SEED = DATA / "seed"                 # the truth: one folder per domain (fact table, gold)
DATASET = DATA / "dataset"           # what the QA system may read: paper.md files (S3)
CACHE = Path(os.environ.get("EVQA_CACHE", _REPO_DATA / "cache"))   # big downloads, never committed
LLM_LOG = Path(os.environ.get("EVQA_LLM_LOG", REPO / "runs" / "llm-calls.jsonl"))


def domain_dir(domain: str) -> Path:
    if not domain.isidentifier():
        raise ValueError(f"bad domain name {domain!r}")
    return SEED / domain


def paper_file(domain: str, paper: str) -> Path:
    """The written paper: the only file of a paper the QA system may read."""
    return DATASET / domain / paper / "paper.md"
