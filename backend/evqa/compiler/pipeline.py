"""The evidence compiler loop for one question: read -> locate -> bind -> execute -> search again for what is open.

    docs = source.read_corpus(corpus.papers("webis")); index = locate.Index(docs)
    out = answer_question("q1", "Which ... ?", index, Meter("q1"))      # dict: spec, result, records, scope, cost

Search is driven by the open obligations of the last execution, never by a model's feeling of confidence:
- an option without a confirmed value  -> rank the unread regions for that option and the measure, bind the best;
- nothing confirmed at all             -> screen the best unread paragraphs (one call for many), bind the hits;
- an open candidate set or an absence  -> read every table of the absence scope and screen every paragraph of it,
                                          so the scope is bounded before "not reported" or an unqualified ranking;
- a need the binder could not compare  -> one new reading of the question (spec.revise), then bind again.
Rounds and sizes are parameters (Limits), meant to be tuned by experiment.

Controlled evidence (experiments): `given` fixes the regions to read (no search, the scope counts as bounded);
`keep_rows` hides the other rows of a table from the grid, to imitate a system that knows only retrieved rows.
"""
from __future__ import annotations

import copy
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from evqa.compiler import bind as B
from evqa.compiler import execute as X
from evqa.compiler import spec as SP
from evqa.compiler.calls import Meter
from evqa.compiler.locate import Index, has_numbers
from evqa.compiler.source import Table, Text

VERSION = "compiler-v1 (8 Dec 2026)"

SCREEN_PROMPT = """Task: say which paragraphs report a number for a measure. Reply with one JSON object and nothing else.

Inputs
- requirements: each with an id and a text; the one with "role": "measure" is what is measured.
- paragraphs: each with an id and its text.

Output JSON: {"report": ["<paragraph id>", ...]}

Rules
- Give the id of every paragraph that states at least one number that is a result or count of the measure requirement, or the gap between two such results. When the requirements hold no measure, any reported result counts. Include it also when you are not sure the other requirements hold: a later step checks them.
- Leave out a paragraph whose numbers are only years, table or section numbers, sample sizes, thresholds or values of another measure, and a paragraph that only talks about a table without giving a number of the measure.
- "report": [] when none does.

Example (another field)
requirements [{"id":"q1","role":"measure","text":"grain yield"},{"id":"q2","role":"thing","text":"variety Kora"}]
paragraphs [{"id":"A/x3","text":"Kora yielded 6.1 t/ha on clay."},{"id":"A/x4","text":"Table 2 lists yields for 2019."},{"id":"A/x9","text":"Mira stays 0.6 t/ha below Kora."}]
{"report":["A/x3","A/x9"]}

requirements: {requirements}
paragraphs:
{paragraphs}
"""


@dataclass
class Limits:
    tables_first: int = 4        # tables bound in the first round
    tables_more: int = 2         # more tables per open obligation
    screen: int = 12             # paragraphs per screen call
    text_bind: int = 3           # screened paragraphs bound per round
    rounds: int = 2              # search rounds after the first execution
    sweep: int = 36              # absence scope: most paragraphs screened to bound it
    scope_tables: int = 10       # absence scope: most tables read to bound it
    workers: int = 3


class _Run:
    def __init__(self, index: Index, meter: Meter, limits: Limits, keep_rows: dict[str, set[str]] | None) -> None:
        self.index, self.meter, self.limits = index, meter, limits
        self.keep_rows = keep_rows or {}
        self.bound: dict[str, B.Bound] = {}
        self.screened_out: set[str] = set()
        self.steps: list[dict[str, Any]] = []

    def region(self, rid: str):
        r = self.index.regions[rid]
        if isinstance(r, Table) and rid in self.keep_rows:
            r = copy.copy(r)
            keep = self.keep_rows[rid]
            r.labels = {k: v for k, v in r.labels.items() if k in keep}
            r.cells = {k: v for k, v in r.cells.items() if k[0] in keep}
            r.unread = {k: v for k, v in r.unread.items() if k[0] in keep}
        return r

    def bind(self, spec: SP.Spec, rids: list[str], why: str) -> None:
        rids = [r for r in dict.fromkeys(rids) if r not in self.bound]
        if not rids:
            return
        with ThreadPoolExecutor(self.limits.workers) as pool:
            got = list(pool.map(lambda rid: B.bind(spec, self.region(rid), self.meter), rids))
        for rid, b in zip(rids, got, strict=True):
            self.bound[rid] = b
        self.steps.append({"action": "bind", "why": why, "regions": rids,
                           "relevant": [b.region for b in got if b.relevant]})

    def screen(self, spec: SP.Spec, rids: list[str], why: str) -> list[str]:
        rids = [r for r in dict.fromkeys(rids) if r not in self.bound and r not in self.screened_out]
        hits: list[str] = []
        size = self.limits.screen
        batches = [rids[i:i + size] for i in range(0, len(rids), size)]

        def one(batch: list[str]) -> list[str]:
            reqs = [{"id": n.id, "role": n.role, "text": n.text} for n in spec.items()]
            paras = "\n".join(B.json.dumps({"id": rid, "text": self.index.regions[rid].raw}, ensure_ascii=False)
                              for rid in batch)
            out = self.meter.ask("screen", SCREEN_PROMPT.replace("{requirements}", B.json.dumps(reqs, ensure_ascii=False))
                                 .replace("{paragraphs}", paras))
            if out is None:
                return list(batch)            # an unreadable screen screens nothing out
            return [str(x) for x in out.get("report") or [] if str(x) in batch]
        with ThreadPoolExecutor(self.limits.workers) as pool:
            for batch, got in zip(batches, pool.map(one, batches), strict=True):
                hits += got
                self.screened_out |= set(batch) - set(got)
        if rids:
            self.steps.append({"action": "screen", "why": why, "regions": len(rids), "hits": hits})
        return hits

    def records(self) -> list[B.Record]:
        return [rec for b in self.bound.values() for rec in b.records]

    def scope(self, spec: SP.Spec, given: bool) -> X.Scope:
        s = X.Scope(inspected=sorted(self.bound), screened_out=sorted(self.screened_out))
        if not given:
            s.uninspected = [r for r in self.index.covering(spec) if r not in self.bound and r not in self.screened_out]
            s.unlocated = [n.text for n in self.index.unlocated(spec) if n.role in ("measure", "thing")]
        for rid in self.bound:
            r = self.index.regions[rid]
            if isinstance(r, Table) and self.bound[rid].relevant:
                if not r.regular:
                    s.irregular.append(rid)
                s.unread_cells += [f"{rid}:{row},{col}" for row, col in self.region(rid).unread]
        return s


def _tables(index: Index, ranked: list[tuple[str, float]]) -> list[str]:
    return [rid for rid, _ in ranked if isinstance(index.regions[rid], Table)]


def _texts(index: Index, ranked: list[tuple[str, float]]) -> list[str]:
    return [rid for rid, _ in ranked if isinstance(index.regions[rid], Text)]


def _next(spec: SP.Spec, res: X.Result, run: _Run) -> bool:
    """One obligation-driven search round; False when there was nothing left to look at."""
    index, lim = run.index, run.limits
    before = len(run.bound) + len(run.screened_out)
    done = set(run.bound) | run.screened_out
    measure = [n for n in spec.needs if n.role == "measure"]
    open_options = [o for o in spec.options for ob in res.obligations
                    if ob.get("option") == o.id and ob["state"] in ("missing", "gap_only", "not_stated", "disputed")]
    if open_options:
        for o in open_options:
            ranked = index.rank(spec, exclude=done, items=[*measure, o])
            ranked = [(rid, s) for rid, s in ranked if index.covers(rid, o)]
            run.bind(spec, _tables(index, ranked)[:lim.tables_more], f"no confirmed value for option {o.text!r}")
            hits = run.screen(spec, _texts(index, ranked)[:lim.screen], f"no confirmed value for option {o.text!r}")
            run.bind(spec, hits[:lim.text_bind], f"screened paragraphs for option {o.text!r}")
    elif res.status == "not_established" and not spec.options:
        # a value was found but a need is not stated for it: look only where that need's words occur
        silent = [n for n in spec.needs for ob in res.obligations if n.text in ob.get("needs", [])]
        silent = list({n.id: n for n in silent}.values())
        ranked = [(rid, s) for rid, s in index.rank(spec, exclude=done)
                  if any(index.covers(rid, n) for n in silent)]
        why = "found but not stated: " + ", ".join(n.text for n in silent)
        run.bind(spec, _tables(index, ranked)[:lim.tables_more], why + " (tables with those words)")
        hits = run.screen(spec, _texts(index, ranked)[:lim.screen], why + " (paragraphs with those words)")
        run.bind(spec, hits[:lim.text_bind], "screened paragraphs")
    elif res.status in ("not_found", "not_reported") and not spec.options:
        ranked = index.rank(spec, exclude=done)
        run.bind(spec, _tables(index, ranked)[:lim.tables_more], "nothing confirmed yet: next tables")
        hits = run.screen(spec, _texts(index, ranked)[:lim.screen], "nothing confirmed yet: best paragraphs")
        run.bind(spec, hits[:lim.text_bind], "screened paragraphs")
    return len(run.bound) + len(run.screened_out) > before


def _bound_scope(spec: SP.Spec, run: _Run) -> None:
    """Read the rest of the absence scope: its tables in full, its paragraphs through the screen."""
    index, lim = run.index, run.limits
    rest = [r for r in index.covering(spec) if r not in run.bound and r not in run.screened_out]
    order = {rid: i for i, (rid, _) in enumerate(index.rank(spec))}
    rest.sort(key=lambda r: order.get(r, len(order)))
    run.bind(spec, [r for r in rest if isinstance(index.regions[r], Table)][:lim.scope_tables],
             "bound the scope: tables that mention the measure and the item")
    hits = run.screen(spec, [r for r in rest if isinstance(index.regions[r], Text)][:lim.sweep],
                      "bound the scope: paragraphs that mention the measure and the item")
    run.bind(spec, hits, "bound the scope: screened paragraphs")


def answer_question(qid: str, question: str, index: Index, meter: Meter, *, limits: Limits | None = None,
                    given: list[str] | None = None, keep_rows: dict[str, set[str]] | None = None,
                    closed: bool = True) -> dict[str, Any]:
    """`given`: read exactly these regions, no search. `closed` (with `given` only): the given regions are declared
    to be the whole scope; False works the scope out from the corpus, so withheld regions show as not inspected."""
    t0 = time.monotonic()
    limits = limits or Limits()
    run = _Run(index, meter, limits, keep_rows)
    spec = SP.read(question, meter)
    out: dict[str, Any] = {"qid": qid, "question": question, "version": VERSION,
                           "prompts": [SP.VERSION, B.VERSION]}
    if spec is None:
        res = X.Result("not_established", "unread", sentence="The question could not be read into a checked form.")
        return _finish(out, None, res, run, X.Scope(), meter, t0)
    if spec.operation == "describe":
        res = X.Result("freeform", "describe", sentence="Free-text route: this question asks for no number.")
        return _finish(out, spec, res, run, X.Scope(), meter, t0)

    def first(spec: SP.Spec) -> X.Result:
        if given is not None:
            run.bind(spec, [r for r in given if r in index.regions and has_numbers(run.region(r))], "given evidence")
        else:
            run.bind(spec, _tables(index, index.rank(spec))[:limits.tables_first], "first round: best tables")
        return X.run(spec, run.records(), run.scope(spec, given is not None and closed))

    res = first(spec)
    remark = next((b.misread for b in run.bound.values() if b.misread), "")
    if remark and not res.used:
        new = SP.revise(spec, remark, meter)
        run.steps.append({"action": "revise", "why": remark, "changed": new is not None})
        if new is not None:
            spec, run.bound, run.screened_out = new, {}, set()
            res = first(spec)
    if given is None:
        for _ in range(limits.rounds):
            if res.status in ("answered", "several", "tie", "qualified") and not res.open_obligations():
                break
            if res.status == "qualified" or not _next(spec, res, run):
                break
            res = X.run(spec, run.records(), run.scope(spec, False))
        open_set = spec.operation in ("list", "series") or (spec.operation == "extreme" and not spec.options)
        if (open_set and res.status in ("answered", "tie", "qualified")) or res.status == "not_found":
            _bound_scope(spec, run)
            res = X.run(spec, run.records(), run.scope(spec, False))
    return _finish(out, spec, res, run, run.scope(spec, given is not None and closed), meter, t0)


def _finish(out: dict[str, Any], spec: SP.Spec | None, res: X.Result, run: _Run, scope: X.Scope, meter: Meter,
            t0: float) -> dict[str, Any]:
    recs = {**{r.id: r for r in run.records()}, **res.records}
    out.update({
        "spec": spec.as_json() if spec else None,
        "status": res.status, "operation": res.operation, "answer": res.answer,
        "sentence": res.sentence + (f" Not addressed: \"{spec.left_out}\"." if spec and spec.left_out else ""),
        "obligations": res.obligations,
        "used": [recs[i].as_json() for i in res.used if i in recs],
        "considered": [recs[i].as_json() for i in res.considered if i in recs],
        "closest": [recs[i].as_json() for i in res.closest if i in recs],
        "scope": vars(scope), "steps": run.steps,
        "bound": {rid: {"relevant": b.relevant, "misread": b.misread, "problems": b.problems,
                        "records": [r.as_json() for r in b.records], "raw": b.raw} for rid, b in run.bound.items()},
        "cost": meter.totals(), "seconds": round(time.monotonic() - t0, 1)})
    return out
