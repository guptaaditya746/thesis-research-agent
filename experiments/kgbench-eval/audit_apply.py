"""Apply the evidence audit to the validation proposals (ids stay as in proposals.fixes.json).

  1. reject      - sets the audit rejected get status "rejected" and the reason;
  2. repair      - every new span is widened to its whole sentence, or to its whole table row; a set that uses
                   table rows also gets the table's header row (so each row says which column is which);
  3. no effect   - a set is dropped when, for some existing gold set of the same point, every passage of that set
                   is in the proposal or lies inside one of its new spans: then the proposal can never be met
                   unless the existing set is met too;
  4. hold        - sets the audit holds for a policy decision keep status "proposed" and get a note.
A dry run applies every remaining set as accepted, on the real corpus.

usage (repo .venv):  python audit_apply.py PROPOSALS.fixes.json DECISIONS.json OUT.fixes.json
"""
from __future__ import annotations

import copy
import json
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "services/thesis-scorer/src")]
from thesis_scorer import kgbench  # noqa: E402

FIXES = REPO / "runs/kgbench/validation/gold_fixes.json"


def line_bounds(text: str, start: int, end: int) -> tuple[int, int]:
    s = text.rfind("\n", 0, start) + 1
    e = text.find("\n", end)
    return s, len(text) if e < 0 else e


def widen(text: str, start: int, end: int) -> tuple[int, int, bool]:
    """Whole sentence, or whole table row. Returns (start, end, is_table_row)."""
    ls, le = line_bounds(text, start, end)
    if text[ls:le].lstrip().startswith("|"):
        return ls, le, True
    # sentence start: after the last ". " (or ? !) before `start` within the line, else line start
    head = [m.end() for m in re.finditer(r"[.!?][)\"'*]*\s+(?=[A-Z(*\"'])", text[ls:start + 1])
            if m.end() <= start - ls]
    s = ls + (head[-1] if head else 0)
    m = re.search(r"[.!?][)\"'*]*(?=\s|$)", text[max(end - 1, s):le])
    e = (max(end - 1, s) + m.end()) if m else le
    return s, max(e, end), False


def table_header(text: str, row_start: int) -> tuple[int, int]:
    """First line of the table block that contains the row starting at `row_start`."""
    s = row_start
    while s > 0:
        prev = text.rfind("\n", 0, s - 1) + 1
        if not text[prev:s - 1].lstrip().startswith("|"):
            break
        s = prev
    return line_bounds(text, s, s)


def main() -> None:
    props, decisions, out_path = (Path(a) for a in sys.argv[1:4])
    data = json.loads(props.read_text())
    dec = json.loads(decisions.read_text())
    gold, evidence, papers, _ = kgbench.load_global(REPO / "runs/kgbench", fixes=FIXES)
    by_id = {q["question_id"]: q for q in gold}

    kept, log = [], {"rejected": [], "repaired": [], "header_added": [], "no_effect": [], "held": []}
    for f in data["fixes"]:
        f = copy.deepcopy(f)
        if f["id"] in dec["reject"]:
            f.update(status="rejected", reason=dec["reject"][f["id"]])
            log["rejected"].append(f["id"])
            kept.append(f)
            continue
        for ref in dec.get("augment", {}).get(f["id"], []):  # e.g. original passage for a citation-fidelity set
            if ref not in evidence:
                raise ValueError(f"{f['id']}: unknown evidence {ref}")
            f["evidence"].append({"gold_evidence": ref})
            log.setdefault("augmented", []).append(f["id"])
        changed, rows = False, []
        for e in f["evidence"]:
            if "gold_evidence" in e:
                continue
            text = papers[e["paper"]]
            s, t, row = widen(text, e["start"], e["end"])
            if (s, t) != (e["start"], e["end"]):
                e.update(start=s, end=t, quote=text[s:t])
                changed = True
            if row:
                rows.append((e["paper"], s))
        for paper, s in {(p, table_header(papers[p], s)[0]) for p, s in rows}:
            hs, he = line_bounds(papers[paper], s, s)
            if not any(e.get("paper") == paper and e["start"] == hs for e in f["evidence"]):
                f["evidence"].insert(0, {"paper": paper, "start": hs, "end": he, "quote": papers[paper][hs:he]})
                log["header_added"].append(f["id"])
        if changed:
            log["repaired"].append(f["id"])
        # no effect: some existing set is implied by this proposal
        q = by_id[f["question_id"]]
        t = f["target"]
        item = next((x for x in q["required_propositions"] if x.get("id") == t), None) or \
            q["essential_qualifications"][int(t[2:]) - 1]
        refs = {e["gold_evidence"] for e in f["evidence"] if "gold_evidence" in e}
        spans = [e for e in f["evidence"] if "gold_evidence" not in e]

        def implied(ref: str) -> bool:
            g = evidence[ref]
            return ref in refs or any(sp["paper"] == g["paper_id"] and sp["start"] <= g["start"] and g["end"] <= sp["end"]
                                      for sp in spans)
        if any(all(implied(r) for r in old) for old in item["evidence_sets"]):
            log["no_effect"].append(f["id"])
            continue
        if f["id"] in dec.get("hold", {}):
            f["note"] = dec["hold"][f["id"]]
            log["held"].append(f["id"])
        kept.append(f)

    out = {**{k: v for k, v in data.items() if k != "fixes"}, "version": data["version"] + "+audit",
           "audit": {"decisions_file": str(decisions), "decided_by": dec["decided_by"], "consulted": dec["consulted"],
                     "date": dec["date"], **log},
           "fixes": kept}
    trial = json.loads(FIXES.read_text())
    trial["fixes"] += [{**f, "status": "accepted"} for f in kept if f["status"] != "rejected"]
    with tempfile.NamedTemporaryFile("w", suffix=".json") as tmp:
        tmp.write(json.dumps(trial))
        tmp.flush()
        kgbench.load_global(REPO / "runs/kgbench", fixes=Path(tmp.name))  # raises if any set does not apply
    out_path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print({k: len(v) for k, v in log.items()}, "remaining proposed:", sum(f["status"] == "proposed" for f in kept))


if __name__ == "__main__":
    main()
