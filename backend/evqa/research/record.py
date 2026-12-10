"""Evaluation records: the system-neutral `eval-record-v1` and the thesis-scorer view.

    rec = eval_record(raw, system_id="evqa-N2", run_id="r1", model="claude-haiku-5-5")
    view = scorer_view(rec, own={"H03_PaperA": "PaperA", ...})      # one collection's ledger ids

`null` means not available; `[]` means available and empty. Exposed = every span shown to the model;
cited = the spans of the evidence ids its claims cite. Exposure is not use: both are kept.
"""
from __future__ import annotations

from typing import Any

SCHEMA = "eval-record-v1"


def merge(spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per document: drop empty spans, merge overlapping or touching ones; sorted."""
    out: list[dict[str, Any]] = []
    for s in sorted((s for s in spans if s["end"] > s["start"]), key=lambda s: (s["document_id"], s["start"])):
        if out and out[-1]["document_id"] == s["document_id"] and s["start"] <= out[-1]["end"]:
            out[-1]["end"] = max(out[-1]["end"], s["end"])
        else:
            out.append({"document_id": s["document_id"], "start": s["start"], "end": s["end"]})
    return out


def eval_record(raw: dict[str, Any], *, system_id: str, run_id: str, model: str) -> dict[str, Any]:
    ev = {e["evidence_id"]: e for e in raw.get("evidence", [])}
    ans = raw.get("answer")
    cited_ids: list[str] = []
    if ans:
        for c in ans.get("claims", []):
            cited_ids += [i for i in c.get("evidence_ids", []) if i in ev and i not in cited_ids]
        for d in (raw.get("calculations") or {}).values():
            cited_ids += [i for i in d.get("evidence_ids", []) if i in ev and i not in cited_ids]
    span = lambda e: {"document_id": e["document_id"], "start": e["start_char"], "end": e["end_char"]}  # noqa: E731
    exposed = merge([span(e) for e in ev.values()])
    cited = merge([span(ev[i]) for i in cited_ids])
    p = raw.get("protocol")
    return {"schema": SCHEMA, "qid": raw["qid"], "system_id": system_id, "run_id": run_id,
            "config": raw.get("config"), "agent_version": raw.get("version"),
            "corpus_version": raw.get("corpus_version"), "model": model,
            "answer": ans.get("answer") if ans else None,
            "status": ans.get("status") if ans else None,
            "verdict": ans.get("verdict") if ans else None,
            "termination": raw.get("termination"), "error": raw.get("error"),
            "cited_documents": sorted({s["document_id"] for s in cited}),
            "cited_passages": cited, "exposed_documents": sorted({s["document_id"] for s in exposed}),
            "exposed_passages": exposed, "resource": raw.get("resource"),
            "ext": {"claims": ans.get("claims") if ans else None, "unresolved": ans.get("unresolved") if ans else None,
                    "protocol": None if p is None else {k: p.get(k) for k in ("protocol_id", "version", "authoring", "sha256", "changes_vs_question")}
                    | {"coverage": (ans or {}).get("protocol_status")},
                    "calculations": raw.get("calculations"), "cited_evidence_ids": cited_ids}}


def scorer_view(rec: dict[str, Any], own: dict[str, str], cited_only: bool = False) -> dict[str, Any]:
    """The thesis-scorer `score-kgbench` input for one collection: passages in ledger paper ids, only papers of the
    scored collection (the scorer refuses others), no empty spans. `cited_only` scores what the answer cites."""
    spans = rec["cited_passages"] if cited_only else rec["exposed_passages"]
    passages = [{"paper": own[s["document_id"]], "start": s["start"], "end": s["end"]} for s in spans if s["document_id"] in own]
    docs = rec["cited_documents"] if cited_only else rec["exposed_documents"]
    out = {"qid": rec["qid"], "system": rec["system_id"], "answer": rec["answer"], "status": rec["status"] or rec["termination"],
           "papers_opened": sorted({own.get(d, d) for d in docs}), "passages": passages,
           "seconds": (rec.get("resource") or {}).get("seconds"), "cost": rec.get("resource")}
    if rec["termination"] in ("failed", "tool_error") and rec["answer"] is None:
        out["error"] = rec.get("error") or rec["termination"]
    return out
