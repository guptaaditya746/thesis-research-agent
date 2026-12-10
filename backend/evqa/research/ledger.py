"""Exposure ledger: one E-id per distinct span of source text shown to the model; D-ids for calculations."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .corpus import Document


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    alias: str
    document_id: str
    document_hash: str
    start_line: int
    end_line: int
    start_char: int
    end_char: int
    text: str
    via: str
    call_no: int

    def to_dict(self) -> dict:
        return asdict(self)


class Ledger:
    def __init__(self):
        self._items: dict[str, Evidence] = {}
        self._key: dict[tuple[str, int, int], str] = {}
        self.calcs: dict[str, dict] = {}
        self.chars_shown = 0

    def expose(self, doc: Document, start_char: int, end_char: int, via: str, call_no: int) -> Evidence:
        key = (doc.alias, start_char, end_char)
        if key in self._key:
            return self._items[self._key[key]]
        text = doc.text[start_char:end_char]
        assert 0 <= start_char < end_char <= len(doc.text) and text, f"empty or bad span {key}"
        eid = f"E{len(self._items) + 1}"
        ev = Evidence(eid, doc.alias, doc.id, doc.sha256, doc.line_of(start_char), doc.line_of(end_char - 1),
                      start_char, end_char, text, via, call_no)
        self._items[eid] = ev
        self._key[key] = eid
        self.chars_shown += len(text)
        return ev

    def get(self, eid: str) -> Evidence | None:
        return self._items.get(eid)

    def all(self) -> list[Evidence]:
        return list(self._items.values())

    def add_calc(self, record: dict) -> str:
        did = f"D{len(self.calcs) + 1}"
        self.calcs[did] = {"derivation_id": did, **record}
        return did
