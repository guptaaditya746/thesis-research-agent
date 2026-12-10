"""Read-only document set: aliases D1..Dn, exact text, line table, lazy structure. No index is built."""
from __future__ import annotations

import hashlib
import re
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path

from .structure import read_paper

FORBIDDEN_PARTS = {"private", "gold", "ledger"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Document:
    alias: str
    id: str
    path: Path
    text: str
    sha256: str
    line_starts: tuple[int, ...]

    @property
    def n_lines(self) -> int:
        return len(self.line_starts)

    def line_of(self, char: int) -> int:
        """1-based line holding the character index."""
        return max(1, bisect_right(self.line_starts, char))

    def span(self, start_line: int, end_line: int) -> tuple[int, int]:
        """Half-open char range of lines start..end (1-based, inclusive); newline of the last line included."""
        a = self.line_starts[start_line - 1]
        b = self.line_starts[end_line] if end_line < self.n_lines else len(self.text)
        return a, b

    def line_text(self, line: int) -> tuple[int, int]:
        """Char range of one line without its newline."""
        a, b = self.span(line, line)
        return a, b - 1 if b > a and self.text[b - 1] == "\n" else b

    @property
    def title(self) -> str:
        m = re.search(r"^#\s+(.+?)\s*$", self.text, re.M)
        return m.group(1) if m else self.id


def _line_starts(text: str) -> tuple[int, ...]:
    starts = [0] if text else []
    starts += [m.end() for m in re.finditer("\n", text) if m.end() < len(text)]
    return tuple(starts)


class Corpus:
    def __init__(self, docs: dict[str, Document]):
        self.docs = docs
        self._by_id = {d.id: d for d in docs.values()}
        self._structure: dict[str, object] = {}
        lines = "\n".join(f"{d.id}:{d.sha256}" for d in sorted(docs.values(), key=lambda d: d.id))
        self.version = sha(lines.encode())

    @classmethod
    def load(cls, root: Path, pattern: str = "*/paper.md") -> "Corpus":
        root = Path(root)
        if FORBIDDEN_PARTS & {p.lower() for p in root.resolve().parts}:
            raise ValueError(f"corpus root {root} contains a private/gold/ledger folder")
        files = sorted(p for p in root.glob(pattern) if p.is_file())
        docs = {}
        for n, p in enumerate(files, 1):
            raw = p.read_bytes()
            if b"\r" in raw:
                raise ValueError(f"{p}: contains carriage returns; refusing to normalise")
            text = raw.decode("utf-8")
            did = p.parent.name
            docs[f"D{n}"] = Document(f"D{n}", did, p, text, sha(raw), _line_starts(text))
        if not docs:
            raise ValueError(f"no files match {pattern!r} under {root}")
        return cls(docs)

    def get(self, key: str) -> Document:
        key = str(key).strip()
        if key in self.docs:
            return self.docs[key]
        if key in self._by_id:
            return self._by_id[key]
        raise KeyError(f"unknown document {key!r}; use an alias from list_documents (D1..D{len(self.docs)})")

    def structure(self, alias: str):
        d = self.get(alias)
        if d.alias not in self._structure:
            self._structure[d.alias] = read_paper(d.id, d.text)
        return self._structure[d.alias]

    def changed(self) -> list[str]:
        """Ids of documents whose file bytes differ from the loaded version (or vanished)."""
        out = []
        for d in self.docs.values():
            try:
                if sha(d.path.read_bytes()) != d.sha256:
                    out.append(d.id)
            except OSError:
                out.append(d.id)
        return out
