"""The toolkit: how an investigating model looks at the structurally read corpus.

    kit = Toolkit(docs)
    text = kit.call({"tool": "search", "query": "..."})        # every tool returns text for the model
    kit.seen                                                   # ids the model has actually been shown

Five tools, each returning original content with stable ids:
  search   ranked word search (BM25) over paragraphs, tables and figures; optional paper / kind filter
  find     exact text: which papers and objects hold these words; with "all": the objects that hold every term
  outline  one paper: its sections, tables and figures with ids (or the list of papers when no paper is given)
  read     one object in full: a section, a paragraph (numbers tagged #1, #2 ...), a table (grid with row and
           column ids, header paths, groups, notes, flags, who mentions it) or a figure
  raw      the untouched text of an object, exactly as it stands in the file

A table view is the same for every question: nothing in it is selected or interpreted. Limits (characters per
result) are settings, not rules; a cut result says so and names the id to read on.
"""
from __future__ import annotations

from typing import Any

from evqa.research.index import Index
from evqa.research.structure import Doc, Figure, Para, Section, Table

LIMIT = 6500


def clip(s: str, n: int = LIMIT, more: str = "") -> str:
    return s if len(s) <= n else s[:n].rstrip() + f"\n... [cut at {n} characters{'; ' + more if more else ''}]"


def view_table(t: Table, doc: Doc | None = None) -> str:
    lines = [f"{t.id}  Table {t.number or '?'}  ({len(t.rows)} rows x {len(t.header)} columns, {t.form})"
             + (f"  in section: {doc.objects[t.section].title}" if doc and t.section in doc.objects else ""),
             f"caption: {t.caption or '(none found)'}"]
    if t.notes:
        lines.append("notes: " + " | ".join(f"{n.id.rsplit('/', 1)[1]} {n.mark} {n.text}" for n in t.notes))
    if t.flags:
        lines.append("reader flags: " + ", ".join(t.flags))
    lines.append("columns: " + " | ".join(f"{c} {t.head(i) or '(no header)'}" for i, c in enumerate(t.columns)))
    lines.append("rows:")
    group = None
    for r in t.rows:
        if r.group != group and r.group:
            lines.append(f"  [group: {r.group}]")
        group = r.group
        if r.broken:
            nums = [c.value.shown for c in r.cells if c.value] + [c.text for c in r.cells if c.unread]
            lines.append(f"  {r.id} BROKEN ({r.broken}; not laid over the columns) raw: {r.raw.strip()[:300]}  numbers: {', '.join(nums)}")
            continue
        cells = []
        for c in r.cells:
            if c.blank:
                cells.append("(empty)")
            elif c.unread:
                cells.append(f"UNREAD[{c.text}]")
            elif c.value is None:
                cells.append(c.text + ("".join(" " + m for m in c.marks)))
            else:
                cells.append(c.text + (" (bold)" if c.bold else ""))
        lines.append(f"  {r.id} | " + " | ".join(cells))
    if doc is not None:
        who = [o.id for o in doc.objects.values() if isinstance(o, Para) and t.id in o.refs]
        if who:
            lines.append("mentioned in: " + ", ".join(who[:8]))
    lines.append(f"(a cell is {t.id}/r<row>c<column>, for example {t.id}/r1c2; add :spread, :low or :high for the part "
                 f"after ± or inside [ ])")
    return "\n".join(lines)


def view_para(p: Para) -> str:
    out, last = "", p.start
    for i, v in enumerate(p.numbers, 1):
        out += p.text[last - p.start:v.end - p.start] + f"⟨#{i}⟩"
        last = v.end
    out += p.text[last - p.start:]
    return f"[{p.id}] {out}"


def view_figure(g: Figure) -> str:
    return (f"{g.id}  Figure {g.number}\ncaption: {g.caption}\n"
            f"(only the caption is text; what the figure draws cannot be read here)")


class Toolkit:
    def __init__(self, docs: dict[str, Doc], index: Index | None = None, papers: list[str] | None = None) -> None:
        self.docs = docs
        self.index = index or Index(docs)
        self.only = papers                       # a hard limit on what may be read (controlled runs)
        self.seen: set[str] = set()
        self.searches: list[dict[str, Any]] = []

    # ------------------------------------------------------------------ lookups
    def obj(self, oid: str) -> tuple[Doc, object] | None:
        pid = oid.split("/")[0]
        doc = self.docs.get(pid)
        if doc is None or (self.only and pid not in self.only):
            return None
        o = doc.objects.get(oid) if "/" in oid else doc
        return (doc, o) if o is not None else None

    def path(self, doc: Doc, sid: str) -> str:
        names = []
        while sid in doc.objects:
            s = doc.objects[sid]
            names.append(s.title)
            sid = s.parent
        return " > ".join(reversed(names))

    def head(self, pid: str) -> str:
        d = self.docs[pid]
        return f"{pid} \"{d.title}\" ({d.byline})"

    # ------------------------------------------------------------------ tools
    def search(self, query: str, paper: Any = None, kind: str | None = None, k: int = 8) -> str:
        scope = self._within(paper)
        hits = self.index.search(query, scope, kind, k)
        self.searches.append({"tool": "search", "query": query, "paper": paper, "kind": kind, "hits": [h_.id for h_ in hits]})
        if not hits:
            return "no object holds any of these words"
        qw = set(h_ for hit in hits for h_ in hit.matched)
        lines = []
        for hit in hits:
            doc = self.docs[hit.paper]
            o = doc.objects[hit.id]
            if isinstance(o, Table):
                rows = [f"{r.id} {' / '.join(r.texts())[:40]}" for r in o.rows
                        if any(w in " ".join(r.texts()).lower() for w in qw)][:6]
                prev = (f"table: {o.caption[:110]} | columns: {'; '.join(o.head(i) for i in range(len(o.header)))[:160]}"
                        + (f" | rows that match: {', '.join(rows)}" if rows else ""))
            elif isinstance(o, Figure):
                prev = f"figure: {o.caption[:200]}"
            else:
                low = o.text.lower()
                at = min([low.find(w) for w in hit.matched if low.find(w) >= 0] or [0])
                a = max(0, at - 90)
                prev = "text: " + ("..." if a else "") + o.text[a:a + 260].replace("\n", " ") + ("..." if a + 260 < len(o.text) else "")
            lines.append(f"{hit.id}  [{self.docs[hit.paper].title[:60]} > {self.path(doc, o.section)[-60:]}]  {prev}")
        return "\n".join(lines)

    def holders(self, terms: list[str], paper: Any = None) -> list[str]:
        """Ids of the objects that hold every one of the terms (exact text)."""
        sets = [{x for v in self.index.find(t, self._within(paper)).values() for x in v} for t in terms if str(t).strip()]
        both = set.intersection(*sets) if sets else set()
        order = {oid: i for i, (oid, *_rest) in enumerate(self.index.units)}
        return sorted(both, key=lambda x: order.get(x, 0))

    def find_all(self, terms: list[str], paper: Any = None) -> str:
        ids = self.holders(terms, paper)
        self.searches.append({"tool": "find", "all": terms, "paper": paper, "hits": ids})
        each = {t: sum(len(v) for v in self.index.find(t, self._within(paper)).values()) for t in terms}
        if not ids:
            return (f"no single object holds all of {terms}. Objects holding each alone: "
                    + ", ".join(f"{t!r}: {n}" for t, n in each.items()))
        return (f"{len(ids)} object(s) hold all of {terms}: " + ", ".join(f"{x}{' (read)' if x in self.seen else ''}" for x in ids[:40])
                + (f" ... (+{len(ids) - 40})" if len(ids) > 40 else ""))

    def _within(self, paper: Any) -> Any:
        """The papers a call may look at: the ones it names, never outside `only`."""
        if not paper:
            return self.only
        want = [paper] if isinstance(paper, str) else [str(p) for p in paper]
        return [p for p in want if not self.only or p in self.only] or ["(none)"]

    def find(self, text: str, paper: Any = None) -> str:
        got = self.index.find(text, self._within(paper))
        self.searches.append({"tool": "find", "text": text, "paper": paper, "hits": [x for v in got.values() for x in v]})
        if not got:
            return f"the exact text \"{text}\" stands nowhere" + (" in these papers" if paper or self.only else " in the corpus")
        lines = [f"\"{text}\" stands in {len(got)} paper(s):"]
        for pid, ids in list(got.items())[:12]:
            tabs = [x for x in ids if "/T" in x]
            figs, txt = [x for x in ids if "/G" in x], [x for x in ids if "/p" in x]
            lines.append(f"  {self.head(pid)[:110]}: tables {', '.join(tabs) or '-'}; figures {', '.join(figs) or '-'}; "
                         f"text {', '.join(txt[:10]) or '-'}" + (f" (+{len(txt) - 10} more)" if len(txt) > 10 else ""))
        if len(got) > 12:
            lines.append(f"  ... and {len(got) - 12} more papers")
        return "\n".join(lines)

    def outline(self, paper: str | None = None) -> str:
        if not paper:
            pids = [p for p in self.docs if not self.only or p in self.only]
            return "\n".join(f"{p} \"{self.docs[p].title}\"" for p in pids)
        got = self.obj(paper)
        if got is None:
            return f"no paper {paper}"
        doc = got[0]
        lines = [self.head(paper)]
        for sid in doc.sections:
            s = doc.objects[sid]
            inner = [x for x in s.items if "/T" in x or "/G" in x]
            extra = ""
            for x in inner:
                o = doc.objects[x]
                extra += f"\n{'  ' * s.level}  {x}: {'Table' if isinstance(o, Table) else 'Figure'} {o.number} - {o.caption[:100]}"
            lines.append(f"{'  ' * (s.level - 1)}{sid}  {s.title}  ({sum(1 for x in s.items if '/p' in x)} paragraphs){extra}")
        return "\n".join(lines)

    def read(self, oid: str) -> str:
        got = self.obj(oid)
        if got is None:
            return f"no object {oid} (use search, find or outline to get ids)"
        doc, o = got
        if isinstance(o, Doc):
            return self.outline(oid)
        self.seen.add(oid)
        if isinstance(o, Table):
            return clip(view_table(o, doc), 9000, f"read single rows with raw {oid}")
        if isinstance(o, Figure):
            return view_figure(o)
        if isinstance(o, Para):
            return f"(in {self.path(doc, o.section)})\n" + view_para(o)
        if isinstance(o, Section):
            lines, shown, size = [f"{o.id}  {self.path(doc, o.id)}"], [], 0
            for n, x in enumerate(o.items):
                it = doc.objects[x]
                if isinstance(it, Para):
                    line = view_para(it)
                elif isinstance(it, Table):
                    line = f"[{x}] Table {it.number}: {it.caption[:140]} ({len(it.rows)} rows; read {x} for the grid)"
                elif isinstance(it, Figure):
                    line = f"[{x}] Figure {it.number}: {it.caption[:200]}"
                else:
                    line = f"[{x}] sub-section: {it.title} (read {x})"
                if size + len(line) > LIMIT and lines[1:]:
                    lines.append(f"... [cut here; not shown: {', '.join(o.items[n:])}; read them one by one]")
                    break
                size += len(line)
                lines.append(line)
                if isinstance(it, Para):
                    shown.append(x)
            self.seen.update(shown)                      # only paragraphs that were really shown count as read
            return "\n".join(lines)
        return f"{oid} cannot be read"

    def raw(self, oid: str) -> str:
        got = self.obj(oid)
        if got is None:
            return f"no object {oid}"
        doc, o = got
        if isinstance(o, Doc):
            return clip(doc.text, LIMIT)
        self.seen.add(oid)
        return clip(doc.text[o.start:o.end], LIMIT)

    def call(self, c: dict[str, Any]) -> str:
        tool = c.get("tool")
        try:
            if tool == "search":
                return self.search(str(c.get("query", "")), c.get("paper"), c.get("kind"), int(c.get("k", 8)))
            if tool == "find" and isinstance(c.get("all"), list):
                return self.find_all([str(x) for x in c["all"]], c.get("paper"))
            if tool == "find":
                return self.find(str(c.get("text", "")), c.get("paper"))
            if tool == "outline":
                return clip(self.outline(str(c["paper"]) if c.get("paper") else None), 16000)
            if tool == "read":
                return self.read(str(c.get("id", "")))
            if tool == "raw":
                return self.raw(str(c.get("id", "")))
        except Exception as e:  # noqa: BLE001 - a malformed call is answered with a message
            return f"the call could not be run ({type(e).__name__}: {e}); check its fields"
        return f"unknown tool {tool!r}"
