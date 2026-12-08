"""Test helper: hand-made rows with typed cells, specs with typed columns, and question links decided by code
(extract/links.by_code; a name written two ways, which the model would judge, counts as "different" here)."""
from __future__ import annotations

from evqa import answer
from evqa.contracts import Dimension, Link, Name, Row, Setting, Spec, StdValue
from evqa.extract import cells, links

TYPES = {"amount": "number", "time": "ordered", "population": "name", "collection": "name", "queries": "ordered",
         "configuration": "name", "significance": "name"}


def dim(key: str, value: str = "", kind: str = "setting", type_: str | None = None) -> Dimension:
    return Dimension(key=key, question=f"Which {key}?", why="w", fixed_value=value, quote=value,
                     type=type_ or TYPES.get(key, "name"), kind=kind)


def spec(qtype: str, subjects: list[Name], measure: Name, *, fixed: dict[str, str] | None = None,
         open_: list[str] = (), result: list[str] = (), **kw) -> Spec:
    dims = [dim(k, v) for k, v in (fixed or {}).items()] + [dim(k) for k in open_ if k not in (fixed or {})] + \
        [dim(k, kind="result") for k in result]
    return Spec(qid="Q", question="", type=qtype, subjects=subjects, measure=measure, dimensions=dims,
                columns=[k for k in open_ if k not in (fixed or {})], **kw)


def row(subject: str, value: str, cells_: dict[str, str], *, paper: str = "P1", unit: str = "",
        comparator: str | None = None, ok: bool = True, dropped: str | None = None, quote: str | None = None,
        start: int = -1) -> Row:
    dec = len(value.split(".")[1]) if "." in value else 0
    cols = [dim(k) for k in cells_]
    settings = [Setting(dimension=k, value=v, quote="" if v == "not stated" else v, source="row")
                for k, v in cells_.items()]
    r = Row(paper=paper, subject=subject, comparator=comparator, measure="M", raw=value,
            std=StdValue(value=value, unit=unit, decimals=dec), quote=quote or f"{subject} {cells_}: {value}",
            quote_ok=ok, dropped=dropped, quote_start=start)
    r.setting_set = cells.cell_set(paper, settings, cols)
    r.settings = r.setting_set.id
    return r


def code_links(s: Spec, rows: list[Row]) -> list[Link]:
    out = []
    for a, b, dims in links.pairs(s, rows):
        lk = links.by_code(a, b, dims)
        out.append(lk or Link(a=a.id, b=b.id, dimensions=[d.key for d in dims], verdict="different", by="code"))
    return out


def run(s: Spec, rows: list[Row]):
    return answer.run(s, rows, code_links(s, rows))
