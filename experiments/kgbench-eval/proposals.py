"""Turn a validation run (validate.py) into reviewable gold-fix proposals. Nothing is accepted here.

  - every proposed evidence set that passed the independent check (verify == "full") becomes one
    add_evidence_set fix with status "proposed" (ids V001 ...), except sets using a passage that only the
    evaluated systems' citations surfaced (system_cited alone): such evidence would favour the system that
    found it, so those sets are dropped and counted;
  - questions decided REVISE_GOLD, AMBIGUOUS, UNRESOLVED or EXCLUDE_FROM_PRIMARY, and passages labelled
    "contradicts", go to a review sheet (markdown) for the thesis author.
A dry run applies all evidence proposals as if accepted, on the real corpus, so a later acceptance cannot fail.

usage (repo .venv):  python proposals.py VALIDATION_DIR OUT_PREFIX
Writes OUT_PREFIX.fixes.json and OUT_PREFIX.review.md.
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "services/thesis-scorer/src")]
from thesis_scorer import kgbench  # noqa: E402

FIXES = REPO / "runs/kgbench/validation/gold_fixes.json"


def main() -> None:
    vdir, prefix = Path(sys.argv[1]), Path(sys.argv[2])
    summary = json.loads((vdir / "summary.json").read_text())
    recs = [json.loads(p.read_text()) for p in sorted(vdir.glob("H*_Q*.json"))]
    base = json.loads(FIXES.read_text())
    gold, _, _, _ = kgbench.load_global(REPO / "runs/kgbench", fixes=FIXES)
    by_id = {q["question_id"]: q for q in gold}

    fixes, n, dropped_system_only, redundant = [], 0, [], []
    for r in recs:
        q = by_id[r["question_id"]]
        quals = {f"QL{i}" for i in range(1, len(q.get("essential_qualifications", [])) + 1)}
        seen = set()
        for s in r["proposed_evidence_sets"]:
            if not s["accepted_by_check"] or (s["point"] not in quals and
                                              s["point"] not in {p["id"] for p in q["required_propositions"]}):
                continue
            if any(set(i["candidate_sources"]) == {"system_cited"} for i in s["evidence_set"]):
                dropped_system_only.append(f"{r['question_id']} {s['point']}")
                continue
            ev = [{"gold_evidence": i["gold_evidence"]} if "gold_evidence" in i else
                  {"paper": i["paper"], "start": i["start"], "end": i["end"], "quote": i["quote"]}
                  for i in s["evidence_set"]]
            item = next((x for x in q["required_propositions"] if x["id"] == s["point"]), None) or \
                (q.get("essential_qualifications", [])[int(s["point"][2:]) - 1] if s["point"] in quals else None)
            refs = {e["gold_evidence"] for e in ev if "gold_evidence" in e}
            if any(set(old) <= refs for old in item["evidence_sets"]):  # contains an existing set: adds nothing
                redundant.append(f"{r['question_id']} {s['point']}")
                continue
            key = (s["point"], json.dumps(ev, sort_keys=True))
            if key in seen:
                continue
            seen.add(key)
            n += 1
            fixes.append({"id": f"V{n:03d}", "op": "add_evidence_set", "question_id": r["question_id"],
                          "target": s["point"], "evidence": ev,
                          "cross_group": any(i["other_group"] for i in s["evidence_set"]),
                          "found_by": f"{summary['validation_version']}: compare + independent verify (full)",
                          "status": "proposed"})
    out = {"version": f"{summary['validation_version']}-proposals", "validation": summary,
           "applies_on": {"gold_fixes_sha256": summary["gold_fixes_sha256"], "corpus_sha256": summary["corpus_sha256"]},
           "dropped_system_cited_only": dropped_system_only,
           "dropped_redundant": redundant, "fixes": fixes}

    # dry run: all proposals accepted, on top of the current fix file
    trial = copy.deepcopy(base)
    trial["fixes"] += [{**f, "status": "accepted"} for f in fixes]
    with tempfile.NamedTemporaryFile("w", suffix=".json") as tmp:
        tmp.write(json.dumps(trial))
        tmp.flush()
        applied = kgbench.load_global(REPO / "runs/kgbench", fixes=Path(tmp.name))[3]["gold_fixes"]["applied"]
    assert len(applied) == len(base["fixes"]) + len(fixes), "dry run did not apply every proposal"
    prefix.with_suffix(".fixes.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")

    lines = [f"# Gold review sheet ({summary['validation_version']})", "",
             f"Decisions: {summary['decisions']}. Evidence sets proposed: {len(fixes)} "
             f"({sum(f['cross_group'] for f in fixes)} cross-group), dry run applied all. "
             f"Dropped because only system citations found the passage: {len(dropped_system_only)}; "
             f"dropped because they contain an existing gold set: {len(redundant)}.", ""]
    for r in recs:
        contra = [l for l in r["labels"] or [] if l["label"] == "contradicts"]
        if r["decision"] in ("KEEP", "EXTEND_EVIDENCE") and not contra:
            continue
        q = by_id[r["question_id"]]
        lines += [f"## {r['question_id']} {r['decision']}", "", f"**Question.** {r['question']}", "",
                  f"**Gold answer.** {q['reference_answer']}", "", f"**Validator.** {r['decision_reason']}", ""]
        for v in r["proposed_revisions"]:
            lines += [f"- Revise `{v['target']}`: {v['problem']}", f"  - Proposed: {v['proposed_text']}"]
        for it in (r["reading"] or {}).get("interpretations", []):
            lines.append(f"- Reading: {it['scope']}: {it['answer_gist']}")
        for l in contra:
            lines.append(f"- Contradicts ({r['passages'][l['passage_id']]['paper']}): {l['reason']}")
        lines += ["", "Decision (Aditya): ", ""]
    prefix.with_suffix(".review.md").write_text("\n".join(lines) + "\n")
    print(len(fixes), "evidence proposals;", len(dropped_system_only), "dropped (system-cited only);",
          len(redundant), "dropped (contain an existing set);", sum(f["cross_group"] for f in fixes), "cross-group;",
          len([l for l in lines if l.startswith("## ")]), "questions to review")


if __name__ == "__main__":
    main()
