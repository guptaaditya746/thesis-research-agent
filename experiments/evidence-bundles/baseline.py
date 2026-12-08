"""Simple baseline: one Haiku answer call, one independent Haiku verifier call, then code.

    EVQA_LM_CACHE=$REPO/runs/evidence-exp/llm-cache.jsonl uv run python ../experiments/evidence-bundles/baseline.py [qid ...]

Per question and evidence condition (retrieved = the passages of evqa's Find hits, screen != "no", exactly what evqa's
Extract reads; curated = bundles.py) the baseline gets the same passages, each with an id "<paper>#<n>", its paper,
section and text, plus per paper the same title and abstract evqa's Extract gets (evqa.extract.core.paper_context).

1. ANSWER (model): a structured answer: status, operation, claims [{id, subject, measure, settings, value, passage,
   quote}], difference {from, to}, missing. The model does no arithmetic and no ranking.
2. VERIFY (model, separate call): sees only the claims' subject/measure/settings/value and the cited passage (with
   its paper's title), never the question, the answer, the status or the operation. Verdict per claim:
   supported | wrong | not_stated, and one short reason.
3. Code: the passage id must be one given; the quote must be inside the cited passage (whitespace-tolerant) and so
   anchored in paper.md (offsets recorded); the value must be a number printed in the quote. A claim is used only
   when code checks pass and the verifier says supported. Code then computes the answer: lookup (the value; more than
   one distinct value = conflict), difference (to - from, with the printed decimals), max/min (ranking), list (the
   set of subjects). status not_reported from the model -> "not reported"; answered but no usable claim ->
   "unresolved".

Outputs: runs/evidence-exp/baseline/<qid>/<condition>/{input.json, answer_raw.json, verify_raw.json, result.json}.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = REPO / "runs" / "evidence-exp"
assert os.environ.get("EVQA_LM_CACHE") == str(OUT / "llm-cache.jsonl"), "set EVQA_LM_CACHE to runs/evidence-exp"
sys.path.insert(0, str(HERE))

from evqa import corpus, lm  # noqa: E402
from evqa.contracts import FindHit, StepLLM, read_jsonl  # noqa: E402
from evqa.extract.core import paper_context  # noqa: E402

MODEL = StepLLM(backend="claude", model="claude-haiku-5-5", think=False)
ATTEMPTS = 3
PROMPT_VERSION = "baseline-answer-v1 / baseline-verify-v1 (8 Dec 2026)"

ANSWER_PROMPT = """Task: answer one research question from the numbered passages below. Use only these passages. Reply with one JSON object and nothing else.

Inputs
- question: the question.
- papers: per paper its id, title and abstract. Background only; never cite it.
- passages: each with an id such as "P-x#2", its paper, its section and its text. Tables come with their caption.

Output JSON
{"status": "answered" | "not_reported",
 "operation": "lookup" | "difference" | "max" | "min" | "list",
 "claims": [{"id": "c1", "subject": "...", "measure": "...", "settings": "...", "value": "...", "passage": "P-x#2", "quote": "..."}],
 "difference": {"from": "c1", "to": "c2"} or null,
 "missing": "..."}

Rules
- A claim is one reported number from one passage. subject: what the number is about (a system, a run, a group). measure: what is measured. settings: every condition the passage states for this number (collection, configuration, group, phase, size, depth), taken from the row label, the column header, the caption or the sentence. value: the number exactly as printed, without the spread after "±".
- quote: copy, character for character, the shortest part of the passage that holds the value and its subject: the table row, or the sentence. Do not add or change any character.
- Make a claim only when its subject, measure and every condition the question names match the passage. A number stated under another condition is not a claim.
- If the question names a condition that no passage states for the matching number, give status "not_reported", no claims, and say in missing which condition is absent and which closest number the passages give instead.
- operation: "lookup" for one number; "difference" when the question asks how much a number changes between two conditions (difference.from = the claim of the starting condition, difference.to = the claim of the end condition); "max" or "min" when it asks which one is higher or lower (one claim per candidate); "list" when it asks for every subject that has a result (one claim per subject, with the number that shows the result).
- Do not compute differences, ranks or totals. Code does that from your claims.

Examples (other fields; the form matters, not the topic)
1) question "What yield did variety Kora give on clay soil?"; passage "F-a#1": "**Table 1.** Grain yield (t/ha) by soil.\\n\\n| Variety | clay | sand |\\n| Kora | 6.1 | 4.9 |"
-> {"status":"answered","operation":"lookup","claims":[{"id":"c1","subject":"Kora","measure":"grain yield (t/ha)","settings":"clay soil","value":"6.1","passage":"F-a#1","quote":"| Kora | 6.1 | 4.9 |"}],"difference":null,"missing":""}
2) question "How much does pupils' reading score change from the first to the third term?"; passage "S-b#3": "Reading score was 41.2 in term 1 and 47.0 in term 3."
-> {"status":"answered","operation":"difference","claims":[{"id":"c1","subject":"pupils","measure":"reading score","settings":"term 1","value":"41.2","passage":"S-b#3","quote":"Reading score was 41.2 in term 1"},{"id":"c2","subject":"pupils","measure":"reading score","settings":"term 3","value":"47.0","passage":"S-b#3","quote":"47.0 in term 3"}],"difference":{"from":"c1","to":"c2"},"missing":""}
3) question "What tensile strength did alloy B reach after aging at 200 C?"; passage "M-c#4": "| Alloy | strength (MPa) |\\n| Alloy B (as cast) | 312 |"
-> {"status":"not_reported","operation":"lookup","claims":[],"difference":null,"missing":"no passage gives alloy B after aging at 200 C; the closest is 312 MPa for alloy B as cast"}

question: {question}

papers:
{papers}

passages:
{passages}
"""

VERIFY_PROMPT = """Task: check each claim against the passage it cites. Reply with one JSON object and nothing else.

Inputs: claims, each with id, subject, measure, settings, value, and the cited passage (with its paper's title).

Output JSON: {"verdicts": [{"id": "c1", "verdict": "supported" | "wrong" | "not_stated", "reason": "one short line"}]}

Rules
- supported: the passage states this value for this subject and this measure, under every setting the claim lists. A setting may come from the caption, the column header, the row label or the sentence.
- wrong: the passage gives a different value, or gives this value for another subject, measure or setting.
- not_stated: the passage does not say one of the claim's parts (a setting the claim lists is nowhere in the passage).
- Judge only what the passage says. Give one verdict per claim id.

Examples (other fields)
1) claim {subject "Kora", measure "grain yield", settings "clay soil", value "6.1"}; passage "**Table 1.** Grain yield by soil.\\n| Variety | clay | sand |\\n| Kora | 6.1 | 4.9 |" -> supported (the clay column holds 6.1 for Kora).
2) claim {subject "Kora", measure "grain yield", settings "sand", value "6.1"}; same passage -> wrong (6.1 is in the clay column; sand is 4.9).
3) claim {subject "alloy B", measure "strength", settings "aged at 200 C", value "312"}; passage "| Alloy B (as cast) | 312 |" -> not_stated (the passage says as cast, no aging).

claims:
{claims}
"""

NUM = re.compile(r"(?<![\w.])[-−]?\d+(?:,\d{3})*(?:\.\d+)?")


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("−", "-").replace(" ", " ")).strip()


def numbers(s: str) -> list[Decimal]:
    out = []
    for m in NUM.findall(s.replace("−", "-")):
        try:
            out.append(Decimal(m.replace(",", "")))
        except Exception:   # noqa: BLE001
            pass
    return out


def parse_json(text: str) -> dict:
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    i, j = t.find("{"), t.rfind("}")
    return json.loads(t[i:j + 1])


def ask(model, prompt: str) -> tuple[dict | None, list[str]]:
    """One prompt, asked again (new recorded attempt) when the reply is not JSON; returns (parsed, raw replies)."""
    raws = []
    for attempt in range(ATTEMPTS):
        out = model(messages=[{"role": "user", "content": prompt}], attempt=attempt)
        raw = out[0] if isinstance(out, list) else str(out)
        raw = raw if isinstance(raw, str) else str(raw.get("text", raw)) if isinstance(raw, dict) else str(raw)
        raws.append(raw)
        try:
            return parse_json(raw), raws
        except Exception:   # noqa: BLE001
            continue
    return None, raws


def passages_of(hits: list[FindHit]) -> list[dict]:
    """The passages evqa's Extract reads (hits with screen != "no"), with baseline ids, in the hits' order."""
    out = []
    for h in hits:
        if h.screen == "no":
            continue
        for n, p in enumerate(h.passages, 1):
            out.append({"id": f"{h.paper}#{n}", "paper": h.paper, "section": p.section, "kind": p.kind,
                        "role": p.role, "start": p.start, "end": p.end, "text": p.text})
    return out


def hits_for(qid: str, condition: str) -> list[FindHit]:
    if condition == "retrieved":
        return read_jsonl(OUT / "evqa" / qid / "shared" / "find.jsonl", FindHit)
    from bundles import curated_hits
    return curated_hits(qid)


def code_checks(claim: dict, by_id: dict[str, dict], texts: dict[str, str]) -> list[str]:
    fails = []
    p = by_id.get(str(claim.get("passage", "")))
    if p is None:
        return [f"passage {claim.get('passage')!r} is not a given passage"]
    quote = str(claim.get("quote") or "")
    if not quote.strip() or norm_ws(quote) not in norm_ws(p["text"]):
        fails.append("quote is not inside the cited passage")
    else:
        claim["_anchor"] = locate(texts[p["paper"]], p, quote)
    val = numbers(str(claim.get("value") or ""))
    if len(val) != 1:
        fails.append(f"value {claim.get('value')!r} is not one number")
    elif val[0] not in numbers(quote):
        fails.append(f"value {claim.get('value')!r} is not printed in the quote")
    return fails


def locate(paper: str, p: dict, quote: str) -> list[int] | None:
    """Offsets of the quote in paper.md, searched inside the passage (whitespace-tolerant)."""
    pat = r"\s+".join(re.escape(w) for w in quote.split())
    m = re.compile(pat).search(paper, p["start"], p["end"])
    return [m.start(), m.end()] if m else None


def decimals(s: str) -> int:
    m = re.search(r"\.(\d+)", s)
    return len(m.group(1)) if m else 0


def compute(ans: dict, usable: list[dict]) -> dict:
    op = ans.get("operation")
    if ans.get("status") == "not_reported":
        return {"kind": "not_reported", "text": "not reported: " + str(ans.get("missing") or "")}
    if not usable:
        return {"kind": "unresolved", "text": "unresolved: no claim passed the checks"}
    if op == "difference":
        d = ans.get("difference") or {}
        ids = {c["id"]: c for c in usable}
        a, b = ids.get(d.get("from")), ids.get(d.get("to"))
        if a is None or b is None:
            return {"kind": "unresolved", "text": "unresolved: a claim of the difference failed the checks",
                    "values": [c["value"] for c in usable]}
        va, vb = Decimal(numbers(a["value"])[0]), Decimal(numbers(b["value"])[0])
        q = Decimal(1).scaleb(-max(decimals(a["value"]), decimals(b["value"])))
        diff = (vb - va).quantize(q)
        return {"kind": "difference", "from": str(va), "to": str(vb), "change": str(diff),
                "direction": "fall" if diff < 0 else "rise" if diff > 0 else "none",
                "text": f"{a['subject']} {a['settings']} {va} -> {b['settings']} {vb}: change {diff}"}
    if op in ("max", "min"):
        rank = sorted(usable, key=lambda c: numbers(c["value"])[0], reverse=(op == "max"))
        return {"kind": op, "winner": rank[0]["subject"],
                "ranking": [{"subject": c["subject"], "value": c["value"], "passage": c["passage"]} for c in rank],
                "text": f"{op}: {rank[0]['subject']} " + "; ".join(f"{c['subject']} {c['value']}" for c in rank)}
    if op == "list":
        subs = sorted({c["subject"] for c in usable})
        return {"kind": "list", "items": subs, "text": "list: " + "; ".join(subs)}
    vals = sorted({str(numbers(c["value"])[0]) for c in usable})
    if len(vals) == 1:
        return {"kind": "lookup", "value": vals[0], "text": f"lookup: {vals[0]}"}
    return {"kind": "conflict", "values": vals, "text": "conflict: " + "; ".join(vals)}


def run_one(q: dict, condition: str) -> dict:
    d = OUT / "baseline" / q["qid"] / condition
    if (d / "result.json").is_file():
        print(q["qid"], condition, "already done", flush=True)
        return json.loads((d / "result.json").read_text())
    d.mkdir(parents=True, exist_ok=True)
    texts = corpus.papers("webis")
    hits = hits_for(q["qid"], condition)
    ps = passages_of(hits)
    for p in ps:
        assert texts[p["paper"]][p["start"]:p["end"]] == p["text"]
    papers = sorted({p["paper"] for p in ps})
    papers_txt = "\n\n".join(f"[{pid}]\n{paper_context(texts[pid])}" for pid in papers)
    pass_txt = "\n\n".join(f"<passage id=\"{p['id']}\" paper=\"{p['paper']}\" section=\"{p['section']}\">\n"
                           f"{p['text']}\n</passage>" for p in ps)
    prompt = ANSWER_PROMPT.replace("{question}", q["question"]).replace("{papers}", papers_txt) \
        .replace("{passages}", pass_txt)
    (d / "input.json").write_text(json.dumps({"question": q["question"], "papers": papers, "passages": ps,
                                              "prompt_chars": len(prompt), "prompt_version": PROMPT_VERSION},
                                             indent=1) + "\n")
    t0 = time.monotonic()
    with lm.counting(f"baseline/{q['qid']}/{condition}/answer") as c_ans:
        model = lm.make_lm(MODEL)
        ans, raws = ask(model, prompt)
    (d / "answer_raw.json").write_text(json.dumps({"parsed": ans, "raw": raws}, indent=1) + "\n")
    t_ans = time.monotonic() - t0
    by_id = {p["id"]: p for p in ps}
    claims = [c for c in ((ans or {}).get("claims") or []) if isinstance(c, dict)]
    for c in claims:
        c["_code_fails"] = code_checks(c, by_id, texts)
    verdicts: dict[str, dict] = {}
    c_ver: dict = {}
    t1 = time.monotonic()
    if claims:
        shown = []
        for c in claims:
            p = by_id.get(str(c.get("passage", "")))
            title = paper_context(texts[p["paper"]]).splitlines()[0] if p else ""
            shown.append({"id": c.get("id"), "subject": c.get("subject"), "measure": c.get("measure"),
                          "settings": c.get("settings"), "value": c.get("value"),
                          "passage": {"paper_title": title, "text": p["text"]} if p else "(no such passage)"})
        vprompt = VERIFY_PROMPT.replace("{claims}", json.dumps(shown, ensure_ascii=False, indent=1))
        with lm.counting(f"baseline/{q['qid']}/{condition}/verify") as cv:
            model = lm.make_lm(MODEL)
            ver, vraws = ask(model, vprompt)
        c_ver = dict(cv)
        (d / "verify_raw.json").write_text(json.dumps({"parsed": ver, "raw": vraws, "shown": shown}, indent=1) + "\n")
        for v in (ver or {}).get("verdicts") or []:
            if isinstance(v, dict):
                verdicts[str(v.get("id"))] = v
    t_ver = time.monotonic() - t1
    for c in claims:
        v = verdicts.get(str(c.get("id")), {})
        c["_verdict"] = v.get("verdict", "missing")
        c["_verdict_reason"] = v.get("reason", "")
        c["_usable"] = not c["_code_fails"] and c["_verdict"] == "supported"
    usable = [c for c in claims if c["_usable"]]
    final = compute(ans or {"status": "answered"}, usable) if ans is not None else \
        {"kind": "unresolved", "text": "unresolved: the answer call gave no JSON"}
    result = {"qid": q["qid"], "condition": condition, "status": (ans or {}).get("status"),
              "operation": (ans or {}).get("operation"), "missing": (ans or {}).get("missing"),
              "claims": claims, "final": final,
              "llm": {"answer": dict(c_ans), "verify": c_ver},
              "seconds": {"answer": round(t_ans, 1), "verify": round(t_ver, 1), "total": round(t_ans + t_ver, 1)}}
    (d / "result.json").write_text(json.dumps(result, indent=1, default=str) + "\n")
    print(q["qid"], condition, json.dumps(final), json.dumps(result["llm"]), flush=True)
    return result


def main() -> None:
    only = sys.argv[1:] or None
    qs = [json.loads(line) for line in (OUT / "questions.jsonl").read_text().splitlines() if line.strip()]
    for q in qs:
        if only and q["qid"] not in only:
            continue
        for cond in ("retrieved", "curated"):
            run_one(q, cond)


if __name__ == "__main__":
    main()
