"""Part 1: how the papers, questions and answer keys are generated (paperfactory.kgbench, five stages).
Drawn from services/paper-factory/src/paperfactory/kgbench/README.md and CONTRACT.md (version 5, 9 Dec 2026).
The example strip uses the counts of runs/kgbench/heldout_H05/private/manifest.json.
"""
from pathlib import Path

from data import D
from diagram import Sheet

PART = "Part 1: Architecture of data generation"


def build(out: Path, first_page: int, ctx: dict) -> int:
    s = Sheet(out, PART, first_page, "PART 1  ·  FIGURE 1  ·  DATA GENERATION",
              "From one research idea to three papers, questions and answer keys",
              "The generator <code>paperfactory.kgbench</code> runs five stages. Haiku writes and judges meaning. "
              "Code checks structure, numbers and positions, and its checks decide.",
              "every model call: Claude Haiku 5.5, no tools||one review and a bounded repair per stage, never a loop")
    BX, BW, IW = (36, 393, 750), 336, 308          # three bands per row; inner box width
    R1, R2, BH, H = 104, 380, 266, 126              # rows, band height, inner box height

    def band(col, row, label, top, bottom):
        x = BX[col]
        s.band(x, row, BW, BH, label)
        s.box(x + 24, row + 4, IW, H, *top)
        s.box(x + 24, row + 4 + H + 6, IW, H, *bottom)
        s.arrow([(x + 24 + IW / 2, row + 4 + H), (x + 24 + IW / 2, row + 4 + H + 6)], lw=1.0)

    band(0, R1, "STAGE 1  ·  COMPACT WORLD", (
        "llm", "1a  ·  HAIKU  ·  generate_world, review_world, repair_world", "Write the plan of all papers",
        "<l>IN</l> the idea as free text, the number of papers. <l>OUT</l> the <b>world</b>: for each paper its knowledge "
        "points (definition, method, result, limitation, claim about a cited paper ...), each with a status such as "
        "established, inferred or open; measurements; tables; links between papers.||"
        "Then one review of the whole world and one repair. <l>OUT</l> the world."), (
        "code", "1b  ·  CODE  ·  study.py validate_study, apply_ops", "Check the plan",
        "Ids and vocabulary (from <code>ontology.ttl</code>); a cited paper is earlier; every link has a claim about the "
        "cited paper; every promised contribution is delivered; a pooled value equals the weighted mean of its parts.||"
        "Code decides whether a review issue is resolved. An open issue <b>stops the run</b>."))

    band(1, R1, "STAGE 2  ·  KNOWLEDGE-GUIDED PAPERS", (
        "code", "2a  ·  CODE  ·  papers.py build_brief, render_tables", "Build one brief per paper, print the tables",
        "The brief lists the paper's knowledge points with their relations, its designs and values, what to say about "
        "each cited paper, and a target length.||"
        "Tables are printed by code from the world's numbers. Nothing is computed that the world does not hold. The "
        "writer only places a marker such as <code>[[TABLE T1]]</code>."), (
        "llm", "2b  ·  HAIKU  ·  write_paper", "Write the prose",
        "<l>GETS</l> its brief, and the published wording of the statements it cites. It never sees the whole "
        "collection.||"
        "<l>MAY</l> choose sections, explain, give background, connect points. <l>MAY NOT</l> add a finding, value, "
        "definition, limitation or claim about a cited paper that the world does not hold. <l>OUT</l> the paper."))

    band(2, R1, "STAGE 3  ·  INTEGRITY, SEVERITY RULE", (
        "code", "3a  ·  CODE  ·  papers.py check_paper, check_citations", "Rule checks first",
        "Required parts are there; each table stands once; no private id in the text; every number in the prose is a "
        "world value, a derived value, a size or a year; no web links; titles and years of cited papers are right.||"
        "Code also labels each later issue: <b>pre-existing</b> or <b>introduced by a repair</b>."), (
        "llm", "3b  ·  HAIKU  ·  check_paper_integrity, repair_passages", "One check per paper, then bounded repair",
        "Compares the paper, sentence by sentence, with the world. Each issue is <b>material</b> (changes meaning or "
        "correctness) or <b>minor</b>.||"
        "<b>Material:</b> one paragraph repair, recheck, one sentence correction, recheck. <b>Minor:</b> recorded only. "
        "A material issue left over marks the collection <b>development-only</b>."))

    band(0, R2, "STAGE 4  ·  QUESTION-FIRST GOLD", (
        "llm", "4a  ·  HAIKU  ·  questions_from_papers, gold_from_passages", "Ask questions, then write the answer key",
        "Questions are written from the <b>finished papers</b>; the world is only a hint. The key per question: "
        "reference answer, <b>required points</b>, essential qualifications, optional context, conclusions an answer "
        "must not draw.||"
        "Each item names its evidence by passage id. Inner list = all needed (AND); outer list = alternatives (OR)."), (
        "code", "4b  ·  CODE  ·  benchmark.py qf_ledger, add_refs", "Build the evidence ledger",
        "Every sentence and table row gets a passage id before Haiku sees the paper.||"
        "For each cited passage code records the <b>exact start and end character</b>, the quote, the section and the "
        "hash of the paper. It checks that every reference exists and that the AND/OR logic holds. It drops a question "
        "that shows a private id or repeats another one."))

    band(1, R2, "STAGE 5  ·  VALIDATION AND AUDIT", (
        "llm", "5a  ·  HAIKU  ·  validation.py: blind, compare, judge, closed book", "Test every question and key",
        "<b>Blind answer:</b> papers and question only. <b>Compare:</b> does it cover the required points? <b>Judge:</b> "
        "is the key unambiguous, supported by its passages, minimal? One gold repair if not. <b>Closed book:</b> can "
        "it be guessed without the papers?||"
        "Only questions with status <b>kept</b> are released."), (
        "code", "5b  ·  CODE  ·  validation.py select, audit.py (8 checks, no model)", "Select, export, audit",
        "A number in a required point must stand in its evidence. At most 20 % plain look-ups.||"
        "<b>Audit:</b> nothing private in the public folder; private files complete; <b>every ledger span equals the "
        "paper text</b>; evidence sets valid; synthetic labels; only kept questions released; citations right; no "
        "material defect left."))

    x = BX[2]
    s.band(x, R2, BW, BH, "OUTPUT")
    s.box(x + 24, R2 + 4, IW, 116, "code", "PUBLIC  ·  all an answering system may see", "public/",
          "<code>papers/paper_a.md</code>, <code>paper_b.md</code>, <code>paper_c.md</code>: plain Markdown, no ids, no plan.||"
          "<code>questions.json</code>: id and wording only.||<code>README.md</code>: says the collection is synthetic.")
    s.cv.saveState()
    s.cv.setDash(2 * 0.75, 3 * 0.75)
    s.hline(R2 + 129, x + 24, x + 24 + IW, lw=2.4)
    s.cv.restoreState()
    s.rect(x + 24 + IW / 2 - 78, R2 + 123, 156, 12, stroke=0)
    s.text(x + 24 + IW / 2, R2 + 132.5, "WALL: KEYS NEVER CROSS IT", 7.6, bold=True, center=True, font="Sans")
    s.box(x + 24, R2 + 4 + 136, IW, 122, "code", "PRIVATE  ·  for scorer and audit only", "private/",
          "<code>study.json</code> the world (plan)  ·  <code>briefs.json</code>  ·  <code>integrity.json</code> every issue and "
          "repair  ·  <code>ledger.json</code> evidence with exact character spans  ·  <code>gold.json</code> the answer keys  ·  "
          "<code>validation.json</code>  ·  <code>manifest.json</code> status, counts, prompt and code versions  ·  "
          "<code>calls.jsonl</code> every Haiku reply.")

    m1 = R1 + BH / 2
    s.arrow([(BX[0] + BW, m1), (BX[1], m1)])
    s.arrow([(BX[1] + BW, m1), (BX[2], m1)])
    gap = (R1 + BH + R2) / 2
    s.arrow([(BX[2] + BW / 2, R1 + BH), (BX[2] + BW / 2, gap), (BX[0] + BW / 2, gap), (BX[0] + BW / 2, R2)])
    m2 = R2 + BH / 2
    s.arrow([(BX[0] + BW, m2), (BX[1], m2)])
    s.arrow([(BX[1] + BW, m2), (BX[2], m2)])
    s.lab(561, gap + 3, "CHECKED PAPERS  (the world goes along as a hint only)", center=True)

    c = D.manifest["counts"]
    integ = c["integrity"]
    rej = c["questions_rejected_by_reason"]
    tok = D.manifest.get("tokens_collection_total") or 0
    s.strip(654, 50, "EXAMPLE  ·  THE COLLECTION PRINTED IN PART 4 (HELD-OUT IDEA H05, STATUS OK)",
            f"World: {sum(c['propositions_by_type'].values())} knowledge points, {c['measurements']} measurements, "
            f"{c['descriptive_tables']} descriptive tables, 3 links; the review found {c['world_review_issues']} issues, "
            f"the one repair resolved {c['world_review_resolved']}. Integrity: {integ['issues_found']} issues found, "
            f"{integ['issues_resolved']} resolved by repair in {integ['papers_repaired']} papers, "
            f"{integ['minor_accepted']} minor ones recorded, {integ['material_unresolved']} material left. Questions: "
            f"{D.manifest['settings']['n_candidates']} candidates, {c['questions_kept']} released, "
            f"{rej.get('no_valid_gold', 0)} dropped for no valid gold, {rej.get('gold_ambiguous', 0)} for ambiguous gold. "
            f"Ledger: {D.n_evidence} evidence spans. Audit: all 8 checks pass."
            + (f" About {tok / 1e6:.1f} million tokens." if tok else ""))
    s.foot(710, [
        ("CODE", "<code>services/paper-factory/src/paperfactory/kgbench/</code>  <b>study.py</b> world  ·  <b>papers.py</b> briefs, "
                 "tables, writer, passages  ·  <b>integrity.py</b> check and repair by severity  ·  <b>benchmark.py</b> questions, "
                 "gold, evidence  ·  <b>validation.py</b>  ·  <b>audit.py</b>  ·  <b>generate.py</b> the run"),
    ], caption="Figure 1. The five stages of the generator. Black title bar and heavy frame: a Haiku call. Grey title bar: "
               "code without a model. Source: kgbench README.md and CONTRACT.md (version 5).")
    return s.save()
