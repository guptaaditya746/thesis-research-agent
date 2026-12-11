"""Traceability score (trace-v1): does each cited statement follow from the text it cites?

Unit: a statement with its citations.
  System N: each claim in answer.claims; its cited text = the evidence passages named by evidence_ids
            (exact char spans, checked here against the document file and its sha256).
  PaperQA2: each answer sentence; citations are "(<name> chunk k)" markers. The chunk number cannot be mapped
            to text (PaperQA2's contexts carry no chunk number), so the cited text = ALL contexts PaperQA2 kept
            from the cited paper(s). This is generous to PaperQA2: more text can only help support.
Judge: the frozen NLI model (cross-encoder/nli-MiniLM2-L6-H768, pinned revision), 1-3 sentence windows like
judge v3, but the cited text is also cut at line breaks (tables) and a too-long unit is cut to fit 512 tokens.
A statement is supported if some window entails it. No gold is used: this measures citation faithfulness only.

usage (inside the thesis-scorer env):
  python trace_score.py DOCS_DIR OUT.json  N:<name>=<answers_dir> ...  PQA:<name>=<answers_dir> ...
  NW:<name>=<answers_dir> is a control: each N claim is checked against all text N was shown from the papers it
  cites (paper-level, as for PaperQA2), to separate citation precision from the size of the cited text.
"""
import hashlib, json, re, sys, time
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).parent))

VERSION = "trace-v1"
MARK = re.compile(r"\s*\(([^()]*chunk[^()]*)\)")


def units(text, hyp, tok):
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", text) if p.strip()]
    out = []
    for p in parts:
        while len(tok(p, hyp)["input_ids"]) > 512:
            p = p[: int(len(p) * 0.8)]
        out.append(p)
    return out


def supported(model, premise, hyp):
    us = units(premise, hyp, model.tokenizer)
    for i in range(len(us)):
        for size in (1, 2, 3):
            if i + size > len(us):
                break
            w = " ".join(us[i:i + size])
            if len(model.tokenizer(w, hyp)["input_ids"]) > 512:
                break
            r = model.pair(w, hyp)
            if max(r, key=r.get) == "entailment":
                return True
    return False


def n_statements(path, docs, check, wide=False):
    r = json.loads(path.read_text())
    ev = {e["evidence_id"]: e for e in r.get("evidence") or []}
    for e in ev.values():
        d = docs[e["document_id"]]
        check["spans"] += 1
        check["exact"] += (hashlib.sha256(d.encode()).hexdigest() == e["document_hash"]
                           and d[e["start_char"]:e["end_char"]] == e["text"])
    calcs = r.get("calculations") or {}
    out = []
    for c in (r.get("answer") or {}).get("claims") or []:
        cited = [ev[i] for i in c.get("evidence_ids") or [] if i in ev]
        if wide:  # control (kind NW): all text N was shown from the cited papers, like PaperQA2's paper-level cites
            papers = {e["document_id"] for e in cited}
            cited = [e for e in ev.values() if e["document_id"] in papers]
        out.append({"text": c["text"], "type": c.get("type"), "cited": bool(cited),
                    "derivation_found": (c.get("derivation_id") in calcs) if c.get("derivation_id") else None,
                    "premise": "\n".join(e["text"] for e in cited),
                    "cites": [[e["document_id"], e["text"]] for e in cited],
                    "cited_chars": sum(e["end_char"] - e["start_char"] for e in cited)})
    return r["qid"], out


def pqa_statements(path):
    r = json.loads(path.read_text())
    by_paper = {}
    for c in r.get("contexts") or []:
        by_paper.setdefault(c["paper"].lower(), []).append(c["text"])
    out, pending = [], []
    for para in re.split(r"\n\s*\n", (r.get("answer") or "").strip()):
        pending = []  # a citation covers the uncited sentences just before it, in the same paragraph only
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])|(?<=\))\s+(?=[A-Z])|\n+", para):
            marks = MARK.findall(s)
            text = MARK.sub("", s).strip()
            if len(text) < 15:
                continue
            st = {"text": text, "type": "sentence", "own_marker": bool(marks), "derivation_found": None}
            out.append(st)
            pending.append(st)
            if marks:
                papers = sorted({m.group(1) for x in marks for m in re.finditer(r"(h\d+paper[a-z])", x.lower())})
                ctx = [t for q in papers for t in by_paper.get(q, [])]
                for x in pending:
                    x.update(cited=True, papers=papers, premise="\n".join(ctx), cited_chars=sum(len(t) for t in ctx),
                             cites=[[q, t] for q in papers for t in by_paper.get(q, [])])
                pending = []
        for x in pending:
            x.update(cited=False, papers=[], premise="", cited_chars=0, cites=[])
    return r["qid"], out


def main():
    docs_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    docs = {p.parent.name: p.read_text(encoding="utf-8") for p in docs_dir.glob("*/paper.md")}
    import score_gpu_model  # the GPU model is needed only here, so trace_llm.py can reuse the parsers
    model = score_gpu_model.GpuMiniLM()
    print("device", model.dev, flush=True)
    result = {"version": VERSION, "nli_model": score_gpu_model.kgbench.MODEL,
              "nli_revision": score_gpu_model.kgbench.REVISION, "systems": {}}
    for arg in sys.argv[3:]:
        kind, rest = arg.split(":", 1)
        name, folder = rest.split("=", 1)
        t0, check, per_q = time.monotonic(), {"spans": 0, "exact": 0}, {}
        for p in sorted(Path(folder).glob("H*_Q??.json")):
            qid, sts = n_statements(p, docs, check, kind == "NW") if kind in ("N", "NW") else pqa_statements(p)
            for s in sts:
                s["supported"] = bool(s["cited"] and s["premise"]) and supported(model, s.pop("premise"), s["text"])
                s.pop("premise", None)
                s.pop("cites", None)
            per_q[qid] = sts
        allst = [s for v in per_q.values() for s in v]
        cited = [s for s in allst if s["cited"]]
        types = {}
        for s in allst:
            t = types.setdefault(s["type"], [0, 0])
            t[0] += 1
            t[1] += s["supported"]
        summary = {"questions": len(per_q), "statements": len(allst),
                   "cited_share": round(len(cited) / len(allst), 3) if allst else None,
                   "own_marker_share": round(sum(s.get("own_marker", s["cited"]) for s in allst) / len(allst), 3) if allst else None,
                   "supported_share": round(sum(s["supported"] for s in allst) / len(allst), 3) if allst else None,
                   "supported_share_of_cited": round(sum(s["supported"] for s in cited) / len(cited), 3) if cited else None,
                   "median_cited_chars_per_statement": median(s["cited_chars"] for s in cited) if cited else None,
                   "by_type": {k: {"n": v[0], "supported": round(v[1] / v[0], 3)} for k, v in types.items()},
                   "exact_span_check": check if kind in ("N", "NW") else "not possible: chunk labels carry no offsets",
                   "derived_with_calculation": sum(bool(s["derivation_found"]) for s in allst if s["type"] == "derived")}
        result["systems"][name] = {"kind": kind, "folder": folder, "summary": summary, "questions": per_q}
        print(name, round(time.monotonic() - t0, 1), "s", json.dumps(summary), flush=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + "\n")


if __name__ == "__main__":
    main()
