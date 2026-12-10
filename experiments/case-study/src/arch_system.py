"""Part 2: the evidence-based system N (python -m evqa.research, mode execute) as it was evaluated.
Drawn from backend/evqa/research (__main__.py, structure.py, index.py, tools.py, agent.py, execute.py) and from
runs/kgbench/heldout_eval/scripts/run_n.sh. The example strip is the stored trace of question H05_Q06.
"""
from pathlib import Path

from data import D
from diagram import Sheet

PART = "Part 2: Architecture of system N"


def build(out: Path, first_page: int, ctx: dict) -> int:
    R1, H1 = 104, 164
    L1, L2 = R1 + H1 + 15, R1 + H1 + 31
    R2, H2 = R1 + H1 + 48, 168
    R3, H3 = R2 + H2 + 34, 112
    s = Sheet(out, PART, first_page, "PART 2  ·  FIGURE 2  ·  SYSTEM N (EVIDENCE-BASED QUESTION ANSWERING)",
              "System N: from a question to an answer with exact references",
              "The model decides where to look and what to say. Code fetches the text, checks every quote and number, "
              "and decides whether an answer is accepted. Entry point: <code>python -m evqa.research</code>, mode execute.",
              "one Haiku call per turn||in this evaluation: at most 50 turns, 30 papers in one library", body=11.9)

    s.box(36, R1, 254, H1, "code", "A  ·  CODE  ·  structure.py, index.py", "Read and index the papers", body=
          "Once per library. Each <code>paper.md</code> becomes sections, paragraphs and tables with ids and <b>exact "
          "character positions</b>. A table row the reader cannot trust is marked BROKEN, never guessed.||"
          "Word index: BM25 ranking plus exact-text lookup. No embeddings, no stored facts.")

    s.box(326, R1, 254, H1, "code", "B  ·  CODE  ·  agent.py start_context()", "First search for one question", body=
          "<l>IN</l> the question text, nothing else.||"
          "A BM25 search with the question gives the start context: the best 2 tables and 3 paragraphs in full, plus "
          "8 short previews on the first turn.||No question type is decided here.")

    s.box(616, R1, 470, H1, "llm", "C  ·  HAIKU  ·  prompt investigate-v6  ·  one call per turn", "Decide the next step",
          cols=2, body=
          "<l>GETS</l> the question, the start context, and everything done so far with its results. Up to 4 tool "
          "calls per turn.||"
          "<l>CANNOT</l> accept its own answer, use text it was shown only as a preview, or copy a number: it points "
          "at a value by id.||"
          "<l>DECIDES</l> what to read; for a descriptive answer the sentences and the quote behind each; for a "
          "numeric answer which cells to use and which operation to run; when to finish.")

    s.box(36, R2, 496, H2, "code", "D  ·  CODE  ·  tools.py  ·  looking", "Look: search, find, outline, read, raw", cols=2, body=
          "<b>search</b> ranked word search (BM25). <b>find</b> exact words, or all objects that hold several names "
          "together. <b>outline</b> sections and tables of a paper.||"
          "<b>read</b> one object in full: a paragraph, a section, or a table as a grid with row and column ids. "
          "<b>raw</b> the untouched source text.||"
          "Every result is original text with ids. Nothing is selected or summarised for the question.||"
          "Code records what was shown in full (<code>seen</code>). Only that may be quoted or pointed at later.")

    s.box(582, R2, 504, H2, "code", "E  ·  CODE  ·  execute.py compute()  ·  checked computing", "Fetch, check, compute", cols=2, body=
          "Code fetches the pointed-at cells and checks: each id exists and was shown in full; a scope is declared and "
          "kept; compared values share unit and cut-off.||"
          "<b>Other reports of the same thing</b> must be included or set aside with a reason taken from the paper. "
          "A ranking takes the whole column.||"
          "Then code does the arithmetic: value, difference, highest or lowest, filter, count, list, trend.||"
          "<l>OUT</l> a result with status ok, several, tie or qualified; or FAILED with what is missing.")

    s.box(36, R3, 544, H3, "code", "F  ·  CODE  ·  agent.py _finish(), execute.py points(), absent()  ·  acceptance",
          "Accept or reject the proposed answer", cols=2, body=
          "<b>points</b>: sentences, each with at least four words copied from a paragraph that was read; a number in "
          "a sentence must be in its quote. <b>use k</b>: a computation that passed. <b>none</b>: a bounded absence.||"
          "Anything else is rejected and the reason goes into the next turn. No accepted answer at the turn limit "
          "gives status <b>exhausted</b>.")

    s.box(616, R3, 220, H3, "code", "G  ·  OUTPUT  ·  <qid>.json", "Answer with its trace", body=
          "Answer sentence; <b>evidence: paper, start and end character</b> of every quote or cell; all checks; every "
          "turn; what was seen; cost.")

    s.box(886, R3, 200, H3, "code", "H  ·  CODE  ·  separate program", "Scoring (Figure 3)", body=
          "An adapter and the scorer compare the record with the private key. N never sees the key.")

    m1 = R1 + H1 / 2
    s.arrow([(290, m1), (326, m1)])
    s.arrow([(580, m1), (616, m1)])
    s.arrow([(850, R1 + H1), (850, R2)], both=True)                                   # C <-> E
    s.arrow([(640, R1 + H1), (640, L1), (284, L1), (284, R2)], both=True)             # C <-> D
    s.arrow([(670, R1 + H1), (670, L2), (557, L2), (557, R3)], both=True)             # C <-> F
    m3 = R3 + H3 / 2
    s.arrow([(580, m3), (616, m3)])
    s.arrow([(836, m3), (886, m3)])
    s.wall(861, R3 - 6, R3 + H3 + 4)
    s.lab(300, L1 + 3, "LOOK  ·  call down, source text with ids up")
    s.lab(858, L1 + 8, "COMPUTE  ·  cell ids down, result or failed checks up")
    s.lab(565, R2 + H2 + 20, "ANSWER  ·  proposal down, rejection with reason up")
    s.lab(861, R3 - 10, "ANSWERING  |  SCORING", center=True)

    rec = D.answers["N"]["Q06"]
    used = rec["result"]["used"]
    first = used[0]
    pid = first["paper"].replace("H05_", "")
    s.strip(R3 + H3 + 12, 62, "EXAMPLE FROM THE STORED TRACE  ·  QUESTION H05_Q06  ·  “" + D.questions["Q06"] + "”",
            f"Turn 1: the start context holds previews from Paper A; the model reads four paragraphs of Paper A in full. "
            f"Turn 2: it proposes {len(used)} sentences, each with a quote. Code finds every quote in a paragraph that was "
            f"read, finds no added number, and accepts. The record then holds, for the first sentence, Paper {pid[-1]} "
            f"characters {first['start']} to {first['end']}, which read “{D.papers[pid][first['start']:first['end']]}”. "
            f"{rec['turns']} turns, {rec['cost']['total']['calls']} model calls, {rec['seconds']:.0f} seconds. "
            f"Of the {D.n_answers['all']} answers in this evaluation, {D.n_answers['points']} are quoted points and "
            f"{D.n_answers['computed']} are checked computations.")

    s.foot(R3 + H3 + 82, [
        ("CODE", "<code>backend/evqa/research/</code>  <b>structure.py</b> reader  ·  <b>index.py</b> BM25 and exact text  ·  "
                 "<b>tools.py</b> look tools  ·  <b>agent.py</b> prompt, turn loop, acceptance  ·  <b>execute.py</b> checks, "
                 "arithmetic, quotes  ·  run script <code>runs/kgbench/heldout_eval/scripts/run_n.sh</code>"),
    ], caption="Figure 2. System N. Only box C is a model call. The loop C–D–E–F repeats until code accepts an answer "
               "or the turn limit is reached. Source: the code of backend/evqa/research.")
    return s.save()
