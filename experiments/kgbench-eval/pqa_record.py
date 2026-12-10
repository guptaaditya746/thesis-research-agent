"""PaperQA2 raw answers -> eval-record-v1 (the same record System N writes), so both systems are compared on one format.

usage: cd backend && uv run --no-sync python ../experiments/kgbench-eval/pqa_record.py LIB PQA_ANSWERS_DIR OUTDIR
  LIB          the eval library (LIB/private/map.json, LIB/public/data/dataset/heldout/<doc id>/paper.md)
  OUTDIR       gets <qid>.record.json per answer and pqa_record.summary.json (how many chunks were mapped)

What PaperQA2 records and how it maps:
- exposed_passages: every chunk PaperQA2 sent to its summary step (`contexts`), mapped back to exact character
  offsets in paper.md with the scorer's rule (exact text, any run of whitespace may differ, must occur once).
  A chunk that does not map is counted in ext.unmapped_contexts, never guessed.
- cited_documents: the papers PaperQA2 cites. cited_passages: null (not available): PaperQA2 cites "paper chunk N"
  but its saved contexts carry no chunk number, so a citation cannot be tied to a span.
- claims: null (PaperQA2 has no claim list). status: abstained if PaperQA2 said it cannot answer, else answered.
- resource.cost_usd: the same Haiku list price as System N (the gateway reported 0).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from evqa.research.engine import PRICE
from evqa.research.record import SCHEMA, merge


def locate(text: str, paper: str) -> tuple[int, int] | None:
    """Same rule as thesis_scorer.kgbench.locate: unique match, whitespace runs may differ."""
    if not text or not text.strip():
        return None
    pattern = r"\s+".join(re.escape(part) for part in text.split())
    found = list(re.finditer(pattern, paper))
    return (found[0].start(), found[0].end()) if len(found) == 1 else None


def record(d: dict, docs: dict[str, str], back) -> dict:
    spans, unmapped = [], []
    for c in d.get("contexts") or []:
        doc = back(c.get("paper", ""))
        span = locate(c.get("text", ""), docs[doc]) if doc in docs else None
        if span is None:
            unmapped.append({"paper": c.get("paper"), "reason": "unknown paper" if doc not in docs else "unmapped or ambiguous chunk"})
        else:
            spans.append({"document_id": doc, "start": span[0], "end": span[1]})
    exposed = merge(spans)
    tok = d.get("tokens") or {}
    i, o = tok.get("prompt"), tok.get("completion")
    cost = None if i is None and o is None else round((i or 0) * PRICE["input_per_token"] + (o or 0) * PRICE["output_per_token"], 6)
    failed = d.get("error") is not None and not d.get("answer")
    return {"schema": SCHEMA, "qid": d["qid"], "system_id": d.get("system", "paperqa2-agent"), "run_id": None,
            "config": "paperqa2 agent", "agent_version": None, "corpus_version": None, "model": PRICE["model"],
            "answer": d.get("answer") or None,
            "status": None if failed else ("abstained" if d.get("cannot_answer") else "answered"), "verdict": None,
            "termination": "failed" if failed else "completed", "error": d.get("error"),
            "cited_documents": sorted({back(c) for c in d.get("citations") or []}), "cited_passages": None,
            "exposed_documents": sorted({s["document_id"] for s in exposed}), "exposed_passages": exposed,
            "resource": {"llm_calls": None, "tool_calls": None, "input_tokens": i, "output_tokens": o,
                         "source_chars_shown": sum(s["end"] - s["start"] for s in exposed),
                         "seconds": d.get("seconds"), "cost_usd": cost, "price": PRICE},
            "ext": {"claims": None, "unresolved": None, "protocol": None, "calculations": None,
                    "contexts": len(d.get("contexts") or []), "unmapped_contexts": unmapped}}


def main() -> int:
    lib, src, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    mp = json.loads((lib / "private/map.json").read_text(encoding="utf-8"))
    root = lib / "public/data/dataset/heldout"
    docs = {lid: (root / lid / "paper.md").read_text(encoding="utf-8") for lid in mp["papers"]}
    # PaperQA2 ids: no underscore, capitalize()d (H01papera)
    back_map = {lid.replace("_", "").capitalize(): lid for lid in mp["papers"]}
    back = lambda p: back_map.get(p, p)  # noqa: E731
    n = ctx = bad = 0
    for f in sorted(src.glob("*_Q*.json")):
        rec = record(json.loads(f.read_text(encoding="utf-8")), docs, back)
        rec["run_id"] = src.parent.name
        (out / f"{rec['qid']}.record.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        n += 1; ctx += rec["ext"]["contexts"]; bad += len(rec["ext"]["unmapped_contexts"])
    summary = {"records": n, "contexts": ctx, "unmapped_contexts": bad}
    (out / "pqa_record.summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
