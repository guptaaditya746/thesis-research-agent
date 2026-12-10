"""PaperQA2 answers -> an arm folder the scorer reads (the N/F answer format).

    python experiments/research-eval/paperqa_arm.py <paperqa-out (shards or answers/)> <run-root>/F_paperqa2 --domain grow50

PaperQA2 answers in free text and cites whole paper chunks. Two steps, both kept simple:
- the answer's values and names are read off its text by one Haiku call per question (copy only, no computing; the
  question and the answer text are all it sees, never the gold);
- its evidence is every context chunk it used, located in the paper by exact text match (a chunk that cannot be
  found is dropped). A chunk is long (up to 5,000 characters), so "supported" is easier to reach than for arms
  that cite a cell or a sentence: disclose this with the scores.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

READ = """You read an answer to a question and copy out what it answers. Do not compute anything and do not use \
your own knowledge: copy only what the answer text states as its answer.

Question: <<q>>

Answer text:
<<a>>

Output one JSON object and nothing else:
{"none": true|false,        // true when the answer says it cannot answer or the information is not available
 "values": ["0.512", ...],  // the number(s) it gives as the answer, in digits (no units, no %; "fourth" -> "4"); [] if none
 "names": ["..."],          // the system name(s) it gives as the answer for a which/list question; for a trend
                            // question one word of: rising, falling, peak, dip, flat, mixed; [] otherwise
 "qualified": true|false}   // true when it says other values or conditions exist, or that it is unsure"""


def ask(prompt: str) -> str:
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(["claude", "-p", "--model", "claude-haiku-5-5", "--tools", "", "--setting-sources", "",
                               "--strict-mcp-config", "--no-session-persistence", "--output-format", "json"],
                              input=prompt, capture_output=True, text=True, cwd=empty, timeout=300)
    return json.loads(done.stdout)["result"]


def locate(texts: dict[str, str], ctx: dict) -> dict | None:
    t, body = texts.get(ctx.get("paper", "")), (ctx.get("text") or "").strip()
    if not t or not body:
        return None
    for probe in (body, body[:300], body[-300:]):
        i = t.find(probe)
        if i >= 0:
            if probe is body:
                return {"paper": ctx["paper"], "start": i, "end": i + len(body)}
            if probe == body[:300]:
                return {"paper": ctx["paper"], "start": i, "end": min(len(t), i + len(body))}
            return {"paper": ctx["paper"], "start": max(0, i + 300 - len(body)), "end": i + 300}
    return None


def one(f: Path, out: Path, texts: dict[str, str]) -> str:
    d = json.loads(f.read_text(encoding="utf-8"))
    qid = d["qid"]
    if d.get("error") or d.get("answer") is None:
        rec = {"qid": qid, "status": "error", "sentence": str(d.get("error", ""))[:300]}
    else:
        try:
            raw = ask(READ.replace("<<q>>", d.get("question_sent", "")).replace("<<a>>", d["answer"]))
            r = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
        except Exception as e:                  # noqa: BLE001
            r = {"none": False, "values": [], "names": [], "qualified": False, "read_error": str(e)[:200]}
        ev = [x for x in (locate(texts, c) for c in d.get("contexts") or []) if x]
        none = bool(r.get("none")) or bool(d.get("cannot_answer"))
        rec = {"qid": qid, "status": "none" if none else ("qualified" if r.get("qualified") else "answered"),
               "qualified": bool(r.get("qualified")), "values": [str(v) for v in r.get("values") or []],
               "names": [str(x) for x in r.get("names") or []], "sentence": d["answer"], "evidence": ev,
               "seconds": d.get("seconds", 0.0), "read": r,
               "cost": {"total": {"calls": 0, "cache_hits": 0, "prompt_tokens": (d.get("tokens") or {}).get("prompt", 0),
                                  "completion_tokens": (d.get("tokens") or {}).get("completion", 0)}}}
    (out / f"{qid}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return qid


def main() -> None:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    domain = sys.argv[sys.argv.index("--domain") + 1] if "--domain" in sys.argv else "webis100"
    texts = {p.parent.name: p.read_text(encoding="utf-8") for p in (REPO / "data/dataset" / domain).glob("*/paper.md")}
    files = sorted(src.glob("**/answers/*.json"))
    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(16) as pool:
        done = list(pool.map(lambda f: one(f, out, texts), files))
    print(f"{len(done)} answers -> {out}")


if __name__ == "__main__":
    main()
