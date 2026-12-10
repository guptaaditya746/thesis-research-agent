"""Controlled test: the first evidence shown lacks the row that decides the answer.

    cd backend && EVQA_LM_CACHE=<file> uv run python ../experiments/research-eval/controlled.py <out-dir> [--gold FILE] [--silent]

Questions: every question of the gold file whose candidate set is three or more cells of one table (rankings,
lists, best-of). For each, code builds a start context that holds the gold table WITHOUT the gold answer's row (for
a list: without the first listed row), plus up to two paragraphs of that paper found by word search. A paragraph
that names the hidden row's label or one of its numbers is left out, so the start context does not give the row
away. This imitates evidence built from retrieved rows. Nothing else changes.

Arms (one run each, same start context for all):
  S-cut    one call, no tools, answer written by the model            -> has only the cut table
  N1-cut   one call, evidence execution allowed                       -> the engine refuses ids that were not read
  F-cut    8 turns with tools, answer written by the model            -> may read the source table
  N-cut    8 turns with tools and evidence execution                  -> may read; code lists the column's rows
  S-full   control: the same one-call answerer with the same layout and NO row removed. It shows what the cut costs.
In the cut arms the table is labelled as an excerpt and keeps its row ids (the gap shows). With --silent nothing
says that rows are missing and the rows carry no ids (what a chunk boundary or a row-level retriever produces);
arms S-silent, N1-silent, F-silent, N-silent.
This is NOT an equal-evidence comparison for F and N: they keep access to the source. It asks one thing: when the
shown evidence misses the decisive row, which design notices or repairs it, and which answers from the excerpt.
Scoring: the normal scorer (score.py) on the same gold.
"""
from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evqa.compiler.calls import Meter
from evqa.research import agent as A
from evqa.research.__main__ import load
from evqa.research.index import Index
from evqa.research.tools import view_para, view_table

REPO = Path(__file__).resolve().parents[2]
SILENT = "--silent" in sys.argv
SEED = REPO / "data/seed/webis100"


def picks(gold: dict) -> dict[str, tuple[str, int]]:
    """qid -> (table id, index of the row to hide)"""
    out = {}
    for qid, g in gold.items():
        if g["kind"] not in ("name", "names", "value") or len(g["pool_facts"]) < 3 or g.get("damage"):
            continue
        tabs = {g["facts"][f]["where"].get("table") for f in g["pool_facts"]}
        first = g["facts"][g["answer_facts"][0]]["where"]
        if len(tabs) == 1 and None not in tabs and "row" in first:
            out[qid] = (first["table"], first["row"])
    return out


def excerpt(docs: dict, index: Index, question: str, tid: str, truth_row: int, world: dict, *, cut: bool, silent: bool) -> str:
    doc = docs[tid.split("/")[0]]
    t = doc.objects[tid]
    wrow = world["tables"][tid]["rows"][truth_row]["cells"]
    label = wrow[world["tables"][tid]["label_col"]]["text"]
    fact_cells = {c["text"].replace("**", "") for c in wrow if c and c["fact"]}
    lines = []
    for ln in view_table(t, doc).split("\n"):
        is_row = bool(re.match(r"\s+r\d+ ", ln))
        if cut and is_row and sum(1 for c in fact_cells if c in ln) >= max(1, len(fact_cells) - 1):
            continue                                        # the hidden row
        if ln.startswith(("mentioned in", "(a cell is")):
            continue
        lines.append(re.sub(r"^(\s+)r\d+ (\| )?", r"\1", ln) if silent and is_row else ln)
    if silent:                  # the cut is not announced: what a chunk boundary or a row-level retriever produces
        lines[0] = re.sub(r"\(\d+ rows x", "(", lines[0])
        head = "Evidence found by a word search:"
    else:
        lines[0] = f"EXCERPT of {tid} (only the rows a word search matched; the table has more rows): " + lines[0]
        head = "Evidence found by a word search (excerpts; read an object in full before relying on it):"
    paras = []
    for h in index.search(question, tid.split("/")[0], "text", 8):
        text = doc.text[doc.objects[h.id].start:doc.objects[h.id].end]
        if label.lower() in text.lower() or any(re.search(rf"(?<![\d.]){re.escape(c.split()[0])}(?![\d])", text) for c in fact_cells):
            continue                                        # this paragraph would give the hidden row away
        paras.append(h.id)
        if len(paras) == 2:
            break
    return ("Papers the question names by title: " + ("; ".join(f"{p} \"{docs[p].title}\"" for p in index.titled(question)) or "none")
            + "\n\n" + head + "\n\n" + "\n".join(lines)
            + "\n\n" + "\n\n".join(view_para(doc.objects[p]) for p in paras))


def main() -> None:
    out = Path(sys.argv[1])
    gold_file = Path(sys.argv[sys.argv.index("--gold") + 1]) if "--gold" in sys.argv else SEED / "questions/test.gold.json"
    gold = json.loads(gold_file.read_text())
    world = json.loads((SEED / "world.json").read_text())
    docs = load("webis100")
    index = Index(docs)
    chosen = picks(gold)
    arms = {"S-cut": ("free", 1), "N1-cut": ("execute", 1), "F-cut": ("free", 8), "N-cut": ("execute", 8), "S-full": ("free", 1)}
    if SILENT:
        arms = {"S-silent": ("free", 1), "F-silent": ("free", 8), "N-silent": ("execute", 8), "N1-silent": ("execute", 1)}
    (out).mkdir(parents=True, exist_ok=True)
    (out / "picked.json").write_text(json.dumps({q: {"table": t, "hidden_row": r, "family": gold[q]["family"]} for q, (t, r) in chosen.items()}, indent=1))

    def context(q: str, arm: str) -> str:
        t, r = chosen[q]
        return excerpt(docs, index, gold[q]["question"], t, r, world, cut=arm != "S-full", silent=SILENT or arm == "S-full")

    shown = {(a, q): context(q, a) for a in arms for q in chosen}
    if "--dry" in sys.argv:
        first = next(iter(chosen))
        print(len(chosen), "questions;", gold[first]["question"], "\n")
        print("\n\n=====\n\n".join(shown[(a, first)] for a in list(arms)[:1] + list(arms)[-1:]))
        return

    def one(job: tuple[str, str]) -> None:
        arm, qid = job
        dest = out / arm / f"{qid}.json"
        if dest.exists():
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        mode, turns = arms[arm]
        r = A.investigate(qid, gold[qid]["question"], docs, Meter(f"cut/{arm}/{qid}"), index=index,
                          limits=A.Limits(turns=turns), mode=mode, start=(shown[(arm, qid)], ""))   # nothing counts as read
        r["shown"] = shown[(arm, qid)]
        dest.write_text(json.dumps(r, ensure_ascii=False, indent=1, default=str))
        print(arm, qid, r["status"], r["sentence"][:120], flush=True)

    jobs = [(a, q) for a in arms for q in chosen]
    with ThreadPoolExecutor(int(sys.argv[sys.argv.index("--parallel") + 1]) if "--parallel" in sys.argv else 6) as pool:
        list(pool.map(one, jobs))
    sub = {q: gold[q] for q in chosen}
    (out / "gold.json").write_text(json.dumps(sub, ensure_ascii=False, indent=1))
    print("done", len(chosen), "questions")


if __name__ == "__main__":
    main()
