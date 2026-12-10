"""The model-facing tools: list_documents, outline, search, read, calculate (+ answer validation).
Every source text shown is registered in the ledger with exactly the characters shown. Aliases only; never paths."""
from __future__ import annotations

import ast
import operator as op
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from .corpus import Corpus, Document
from .ledger import Ledger
from .search import search as run_search


@dataclass
class ToolSettings:
    snippet_chars: int = 400
    read_max_lines: int = 80
    read_max_chars: int = 8000
    list_limit: int = 50
    search_limit: int = 30


class ToolError(Exception):
    """A problem the model can fix; the message is returned as the tool result."""


NUM_RE = re.compile(r"(?<![A-Za-z0-9.])\d+(?:\.\d+)?")


def numbers(text: str) -> set[Decimal]:
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    return {Decimal(m) for m in NUM_RE.findall(text)}


_BIN = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.Pow: op.pow}
_CMP = {ast.Lt: op.lt, ast.LtE: op.le, ast.Gt: op.gt, ast.GtE: op.ge, ast.Eq: op.eq, ast.NotEq: op.ne}
_FUN = {"abs": abs, "min": min, "max": max, "round": round}


def safe_eval(expr: str, names: dict[str, float]):
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.Name) and n.id in names:
            return names[n.id]
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return -ev(n.operand) if isinstance(n.op, ast.USub) else ev(n.operand)
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(b) > 100:
                raise ToolError("exponent too large")
            return _BIN[type(n.op)](a, b)
        if isinstance(n, ast.Compare) and all(type(o) in _CMP for o in n.ops):
            left = ev(n.left)
            for o, c in zip(n.ops, n.comparators):
                right = ev(c)
                if not _CMP[type(o)](left, right):
                    return False
                left = right
            return True
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUN and not n.keywords:
            return _FUN[n.func.id](*[ev(a) for a in n.args])
        raise ToolError(f"not allowed in an expression: {ast.dump(n)[:60]}")
    try:
        return ev(ast.parse(expr.strip(), mode="eval"))
    except SyntaxError as e:
        raise ToolError(f"cannot parse expression: {e.msg}")
    except ZeroDivisionError:
        raise ToolError("division by zero")


class Toolkit:
    def __init__(self, corpus: Corpus, ledger: Ledger, settings: ToolSettings | None = None):
        self.corpus, self.ledger, self.s = corpus, ledger, settings or ToolSettings()
        self.tool_calls = 0
        self.actions: list[dict] = []
        self._eids: list[str] = []
        self._call_no = 0

    # ---- dispatch
    def call(self, c: dict, call_no: int) -> str:
        self.tool_calls += 1
        self._call_no, self._eids = call_no, []
        name = c.get("tool") or c.get("name") if isinstance(c, dict) else None
        args = {k: v for k, v in c.items() if k not in ("tool", "name")} if isinstance(c, dict) else {}
        if isinstance(c, dict) and isinstance(c.get("args"), dict):
            args = c["args"]
        fn = getattr(self, f"t_{name}", None) if isinstance(name, str) else None
        note = ""
        try:
            if fn is None:
                raise ToolError(f"unknown tool {name!r}; tools: list_documents, outline, search, read, calculate")
            out = fn(**args)
        except ToolError as e:
            out = f"error: {e}"
        except TypeError as e:
            out = f"error: bad arguments for {name}: {e}"
        except KeyError as e:
            out = f"error: {e.args[0]}"
        except Exception as e:  # never raise into the loop
            out = f"error: {type(e).__name__}: {e}"
        if out.startswith("error:"):
            note = out[:200]
        self.actions.append({"call_no": call_no, "tool": name, "args": args, "evidence_ids": list(self._eids), "note": note})
        return out

    # ---- helpers
    def _show(self, doc: Document, a: int, b: int, via: str) -> str:
        """Register chars [a,b) and return the rendered header `[E7] D2 L45-47`."""
        ev = self.ledger.expose(doc, a, b, via, self._call_no)
        self._eids.append(ev.evidence_id)
        lines = f"L{ev.start_line}" if ev.start_line == ev.end_line else f"L{ev.start_line}-{ev.end_line}"
        return f"[{ev.evidence_id}] {doc.alias} {lines}"

    @staticmethod
    def _int(v, name, default=None) -> int:
        if v is None:
            if default is None:
                raise ToolError(f"{name} is required")
            return default
        try:
            return int(v)
        except (TypeError, ValueError):
            raise ToolError(f"{name} must be an integer")

    def _doc(self, v) -> Document:
        if not v:
            raise ToolError("doc is required (an alias such as D1)")
        return self.corpus.get(v)

    # ---- tools
    def t_list_documents(self, filter: str | None = None, offset: int = 0, limit: int | None = None) -> str:
        offset, limit = self._int(offset, "offset", 0), self._int(limit, "limit", self.s.list_limit)
        docs = [d for d in self.corpus.docs.values() if not filter or filter.lower() in (d.title + " " + d.alias).lower()]
        page = docs[offset:offset + limit]
        rows = [f"{d.alias} | {d.title} | {d.n_lines} lines" for d in page]
        end = offset + len(page)
        head = f"documents {offset + 1 if page else 0}-{end} of {len(docs)}" + (f"; next offset={end}" if end < len(docs) else " (complete)")
        return "\n".join([head] + rows)

    def t_outline(self, doc: str | None = None) -> str:
        d = self._doc(doc)
        st = self.corpus.structure(d.alias)
        out = [f"{d.alias} outline (headings and captions are document text; read lines to cite them)"]
        for sid in st.sections:
            s = st.objects[sid]
            out.append(f"{'  ' * max(0, s.level - 1)}{'#' * s.level} {s.title}  L{d.line_of(s.start)}-{d.line_of(max(s.start, s.end - 1))}")
        for o in st.objects.values():
            if o.kind == "table":
                a, b = self.table_extent(o)
                out.append(f"TABLE {o.number or '?'}: {o.caption[:120]}  L{d.line_of(a)}-{d.line_of(b - 1)}")
            elif o.kind == "figure":
                out.append(f"FIGURE {o.number or '?'}: {o.caption[:120]}  L{d.line_of(o.start)}-{d.line_of(max(o.start, o.end - 1))}")
        return "\n".join(out)

    @staticmethod
    def table_extent(t) -> tuple[int, int]:
        pts = [(t.start, t.end)] + ([t.caption_at] if t.caption_at else []) + [(n.start, n.end) for n in t.notes] + list(t.spans)
        return min(p[0] for p in pts), max(p[1] for p in pts)

    def t_search(self, queries, mode: str = "literal", docs: list[str] | None = None, case: bool = False,
                 result: str = "snippets", context: int = 0, offset: int = 0, limit: int | None = None) -> str:
        if isinstance(queries, str):
            queries = [queries]
        if not isinstance(queries, list) or not queries or not all(isinstance(q, str) for q in queries):
            raise ToolError("queries must be a non-empty list of strings")
        if result not in ("documents", "snippets"):
            raise ToolError("result must be documents or snippets")
        context = min(max(self._int(context, "context", 0), 0), 5)
        limit = self._int(limit, "limit", self.s.search_limit)
        offset = self._int(offset, "offset", 0)
        r = run_search(self.corpus, queries, mode, docs, bool(case), context, offset, limit)
        errs = [f"error: {e}" for e in r.errors]
        if result == "documents":
            lines = [f"{r.total} matching lines in {len(r.per_doc_counts)} of {len(self.corpus.docs)} documents"]
            for a in sorted(r.per_doc_counts, key=lambda x: int(x[1:])):
                lines.append(f"{a}: " + ", ".join(f"{q!r}={n}" for q, n in r.per_doc_counts[a].items()))
            return "\n".join(lines + errs)
        head = (f"showing {offset + 1 if r.hits else 0}-{offset + len(r.hits)} of {r.total}; "
                + (f"next offset={r.next_offset}" if r.next_offset is not None else "(complete)"))
        out = [head] + errs
        for h in r.hits:
            d = self.corpus.docs[h.alias]
            if h.score is not None:
                out.append(f"lexical similarity {round(h.score)} (rapidfuzz partial_ratio, line)")
            for ln in range(max(1, h.line - context), min(d.n_lines, h.line + context) + 1):
                s, e = d.line_text(ln)
                if e <= s:
                    continue
                if ln == h.line and e - s > self.s.snippet_chars:
                    s, e = self._window(s, e, h.start_char, h.end_char)
                out.append(f"{self._show(d, s, e, 'search')}: {d.text[s:e]}")
            if context:
                out.append("--")
        return "\n".join(out)

    def _window(self, ls: int, le: int, ms: int, me: int) -> tuple[int, int]:
        n = self.s.snippet_chars
        start = max(ls, ms - max(0, n - (me - ms)) // 2)
        end = min(le, start + n)
        return max(ls, end - n), end

    def t_read(self, doc: str | None = None, start_line=None, end_line=None, expand: str = "none") -> str:
        d = self._doc(doc)
        start = self._int(start_line, "start_line")
        if not 1 <= start <= d.n_lines:
            raise ToolError(f"start_line must be 1..{d.n_lines} for {d.alias}")
        end = min(d.n_lines, self._int(end_line, "end_line", min(d.n_lines, start + self.s.read_max_lines - 1)))
        if end < start:
            raise ToolError("end_line is before start_line")
        note = ""
        if expand not in ("none", "paragraph", "table", "section"):
            raise ToolError("expand must be none, paragraph, table or section")
        if expand != "none":
            span = self._expand(d, start, expand)
            if span:
                start, end = span
                note = f"expanded to the {expand}: lines {start}-{end}. "
            else:
                note = f"no {expand} found at line {start}; plain read. "
        if end - start + 1 > self.s.read_max_lines:
            note += f"cut at {self.s.read_max_lines} lines; continue with start_line={start + self.s.read_max_lines}. "
            end = start + self.s.read_max_lines - 1
        a, b = d.span(start, end)
        while b > a and d.text[b - 1] == "\n":
            b -= 1
        if b - a > self.s.read_max_chars:
            cut = d.text.rfind("\n", a, a + self.s.read_max_chars)
            b = cut if cut > a else a + self.s.read_max_chars
            note += f"cut at {self.s.read_max_chars} characters; continue with start_line={d.line_of(b) + (1 if d.text[b:b + 1] == chr(10) else 0)}. "
        if b <= a:
            return f"{d.alias} L{start}-{end} is blank"
        head = self._show(d, a, b, "read")
        return f"{head}:\n{d.text[a:b]}" + (f"\n({note.strip()})" if note else "")

    def _expand(self, d: Document, line: int, kind: str) -> tuple[int, int] | None:
        if kind == "paragraph":
            blank = lambda k: not d.text[slice(*d.line_text(k))].strip()
            if blank(line):
                return None
            a = b = line
            while a > 1 and not blank(a - 1):
                a -= 1
            while b < d.n_lines and not blank(b + 1):
                b += 1
            return a, b
        st = self.corpus.structure(d.alias)
        best = None
        for o in st.objects.values():
            if kind == "table" and o.kind == "table":
                s, e = self.table_extent(o)
            elif kind == "section" and o.kind == "section":
                s, e = o.start, o.end
            else:
                continue
            a, b = d.line_of(s), d.line_of(max(s, e - 1))
            if a <= line <= b and (best is None or b - a < best[1] - best[0]):
                best = (a, b)
        return best

    def t_calculate(self, expression: str | None = None, inputs: dict | None = None) -> str:
        if not isinstance(expression, str) or not expression.strip():
            raise ToolError("expression is required")
        inputs = inputs or {}
        if not isinstance(inputs, dict):
            raise ToolError("inputs must be an object {name: {value, evidence}}")
        vals, rec = {}, {}
        for name, spec in inputs.items():
            if not isinstance(spec, dict) or "value" not in spec or "evidence" not in spec:
                raise ToolError(f"input {name!r} needs value and evidence")
            ev = self.ledger.get(str(spec["evidence"]))
            if ev is None:
                raise ToolError(f"input {name!r}: evidence {spec['evidence']!r} was never shown")
            v = spec["value"]
            if isinstance(v, bool) or not isinstance(v, (int, float, str)):
                raise ToolError(f"input {name!r}: value must be a number")
            try:
                dv = Decimal(str(v).replace(",", "").strip().replace("−", "-"))
            except InvalidOperation:
                raise ToolError(f"input {name!r}: {v!r} is not a number")
            text = re.sub(r"(?<=\d),(?=\d{3})", "", ev.text).replace("−", "-")
            found = {Decimal(m) for m in re.findall(r"(?<![A-Za-z0-9.])-?\d+(?:\.\d+)?", text)}
            if dv not in found:
                raise ToolError(f"input {name!r}: {v} does not appear in {ev.evidence_id}")
            vals[name] = float(dv)
            rec[name] = {"value": v, "evidence": ev.evidence_id}
        result = safe_eval(expression, vals)
        if isinstance(result, float):
            result = float(f"{result:.12g}")
        did = self.ledger.add_calc({"expression": expression, "inputs": rec, "evidence_ids": sorted({r["evidence"] for r in rec.values()}),
                                    "result": result, "call_no": self._call_no})
        return f"{did} = {result}"

    # ---- answer check
    def validate_answer(self, ans: dict) -> list[str]:
        if not isinstance(ans, dict):
            return ["the answer must be a JSON object"]
        bad = []
        for k in ("answer", "status", "claims"):
            if k not in ans:
                bad.append(f"missing field {k}")
        if bad:
            return bad
        if not isinstance(ans["answer"], str) or not ans["answer"].strip():
            bad.append("answer must be non-empty text")
        if ans["status"] not in ("answered", "partial", "abstained"):
            bad.append("status must be answered, partial or abstained")
        if ans.get("verdict") not in ("supported", "contradicted", "insufficient_evidence", None):
            bad.append("verdict must be supported, contradicted, insufficient_evidence or null")
        if not isinstance(ans["claims"], list):
            return bad + ["claims must be a list"]
        claim_nums: set[Decimal] = set()
        for i, c in enumerate(ans["claims"], 1):
            cid = c.get("claim_id", f"#{i}") if isinstance(c, dict) else f"#{i}"
            if not isinstance(c, dict) or not isinstance(c.get("text"), str) or not c["text"].strip():
                bad.append(f"claim {cid}: text is required")
                continue
            claim_nums |= numbers(c["text"])
            eids = c.get("evidence_ids") or []
            if not isinstance(eids, list):
                bad.append(f"claim {cid}: evidence_ids must be a list")
                continue
            if c.get("type") not in ("reported", "derived", "inferred"):
                bad.append(f"claim {cid}: type must be reported, derived or inferred")
            cited = []
            for e in eids:
                if str(e).startswith("D"):
                    if e not in self.ledger.calcs:
                        bad.append(f"claim {cid}: calculation {e} does not exist")
                elif self.ledger.get(e) is None:
                    bad.append(f"claim {cid}: evidence {e} was never shown")
                else:
                    cited.append(self.ledger.get(e))
            if c.get("type") == "reported":
                if not cited:
                    bad.append(f"claim {cid}: a reported claim must cite at least one shown evidence id")
                else:
                    have = set().union(*(numbers(ev.text) for ev in cited))
                    for n in sorted(numbers(c["text"]) - have):
                        bad.append(f"claim {cid}: number {n} does not appear in the cited evidence")
            if c.get("type") == "derived":
                dids = [x for x in [c.get("derivation_id")] + list(eids) if isinstance(x, str) and x.startswith("D")]
                if not any(x in self.ledger.calcs for x in dids):
                    bad.append(f"claim {cid}: a derived claim must cite an existing calculation id (D1, ...)")
        for n in sorted(numbers(ans["answer"]) - claim_nums) if isinstance(ans["answer"], str) else []:
            bad.append(f"number {n} in the answer is not stated in any claim")
        return bad
