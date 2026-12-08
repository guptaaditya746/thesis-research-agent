"""Prompt examples are not copies of the test questions (overfitting fix 1, 8 Dec 2026; docs/design/evqa-protocol.md).

The prompts' examples once were renamed copies of the Webis practice questions (OrbitRank for QuillRank, "Does
fine-tuning change MinoDense's recall on BeachNews ..." for p03) and of the medical guard questions. Such examples
teach the answers to the questions they are scored on. Every prompt of evqa (every dspy.Signature: its text and its
field descriptions, and the Field descriptions of the pydantic models in the same modules) is checked against every
question set that scores evqa: the Webis question files under data/dataset/webis/questions/ (practice, and the locked
test file once it exists) and the medical guard questions (backend/evqa/guard/medical).

Check (a), words: no prompt uses a word of a question that is not a plain question word (GENERIC below). Words are
compared after lowercasing and a light stem, and names are also split into their parts ("LanternDense" -> lantern,
dense; "nDCG@10" -> ndcg), so a renamed copy that keeps a part ("OrbitRank": rank) is caught. Two adjacent question
words that are not stop words ("search interface", "body weight") may not appear together either; this catches the
GENERIC words the prompts need on their own (search, time, score) when a question uses them as a phrase.

Check (b), wording: no quoted example in a prompt (a quoted span of at least MIN_WORDS words) is worded like a
question. Names (a capital letter inside a word or after the first word, or letters with digits or @) and numbers
are replaced by placeholders first, so a renamed copy scores like the original. Two scores on the word sets:
Jaccard >= JACCARD, or containment (shared words / words of the shorter one) >= CONTAIN when the shorter one has at
least MIN_CONTAIN words. The thresholds sit above every score between two questions of different sets that were
written independently (test_thresholds_separate_independent_questions; on 8 Dec 2026 the highest were 0.29 Jaccard
and 0.50 containment), and below the old copies (p03 copy 0.82 Jaccard, p04 copy 1.0 containment over 7 words,
guard p9 copy 0.63 Jaccard: test_check_catches_the_old_copies).
"""
from __future__ import annotations

import ast
import json
import re
from itertools import pairwise
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[1]
WEBIS_QUESTIONS = REPO / "data" / "dataset" / "webis" / "questions"
GUARD_QUESTIONS = PKG / "guard" / "medical" / "dataset" / "medical" / "questions"
PROMPT_MODULES = ["spec/prompts.py", "find/prompts.py", "extract/prompt.py", "extract/paper_columns.py",
                  "extract/links.py", "directed/prompts.py"]

JACCARD = 0.5
CONTAIN = 0.8
MIN_CONTAIN = 6
MIN_WORDS = 4

STOP = {"a", "an", "the", "of", "on", "in", "at", "to", "as", "and", "or", "if", "it", "its", "is", "are", "was",
        "be", "been", "by", "for", "with", "from", "than", "that", "this", "these", "do", "does", "did", "have", "has",
        "what", "which", "how", "when", "who", "whom", "would", "could", "can", "any", "each", "all", "not", "no",
        "per", "they", "them", "their", "there", "into", "so", "s"}
# Question words every field's questions use; the prompts need them to show the question forms (lookup, best, trend,
# effect, list). Reviewed by hand: no name, collection, population, measure or field word. "search", "papers",
# "reported", "setting" and "type" are words of evqa itself (pipeline words, field names of the contract).
GENERIC = STOP | {"much", "many", "more", "most", "less", "change", "effect", "affect", "lead", "highest", "lowest",
                  "best", "greater", "larger", "lower", "higher", "reduction", "mean", "average", "score", "agree",
                  "differ", "setting", "paper", "reach", "time", "go", "significant", "long", "need", "give", "take",
                  "build", "evaluated", "test", "search", "report", "type", "same", "other", "one", "two", "three", "goes"}


def _stem(w: str) -> str:
    w = w.lower().removesuffix("'s").removesuffix("’s")
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _parts(token: str) -> set[str]:
    """A token, its hyphen parts, its camel-case parts and its letters before @ ("nDCG@10" -> ndcg)."""
    out = {token}
    out |= set(re.split(r"[-/]", token))
    for piece in re.split(r"[-/@]", token):
        out |= set(re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", piece))
    return {_stem(p) for p in out if len(p) >= 2 and not p.isdigit()}


def _tokens(text: str) -> list[str]:
    return [t.strip(".,;:!?()[]{}\"'") for t in re.findall(r"[A-Za-z0-9@][\w@.\-'’]*", text)]


def _generic() -> set[str]:
    return {_stem(w) for w in GENERIC}


def question_terms(questions: list[str]) -> tuple[set[str], set[tuple[str, str]]]:
    """The forbidden words (stems) and adjacent word pairs of these questions."""
    words: set[str] = set()
    pairs: set[tuple[str, str]] = set()
    for q in questions:
        toks = [t for t in _tokens(q) if t]
        for t in toks:
            words |= _parts(t) - _generic()
        for a, b in pairwise(toks):
            sa, sb = _stem(a), _stem(b)
            if not (sa in STOP or sb in STOP or a.isdigit() or b.isdigit()):
                pairs.add((sa, sb))
    return words, pairs


def word_hits(text: str, words: set[str], pairs: set[tuple[str, str]]) -> set[str]:
    toks = [t for t in _tokens(text) if t]
    got = {p for t in toks for p in _parts(t) if p in words}
    got |= {f"{_stem(a)} {_stem(b)}" for a, b in pairwise(toks) if (_stem(a), _stem(b)) in pairs}
    return got


def _shape(text: str) -> set[str]:
    """The word set of a sentence with names and numbers replaced by placeholders."""
    out: set[str] = set()
    for i, t in enumerate(_tokens(text)):
        if not t:
            continue
        if re.fullmatch(r"[\d.,%]+", t):
            out.add("<num>")
        elif re.search(r"[\d@]", t) or re.search(r".[A-Z]", t) or (i > 0 and t[0].isupper()):
            out.add("<name>")
        else:
            out |= {_stem(p) for p in re.split(r"-", t) if p}
    return out


def similarity(a: str, b: str) -> tuple[float, float, int]:
    """Jaccard, containment and the size of the smaller word set of two sentences' shapes."""
    sa, sb = _shape(a), _shape(b)
    inter = len(sa & sb)
    small = min(len(sa), len(sb)) or 1
    return inter / (len(sa | sb) or 1), inter / small, small


def too_close(a: str, b: str) -> bool:
    jac, con, small = similarity(a, b)
    return jac >= JACCARD or (con >= CONTAIN and small >= MIN_CONTAIN)


def quoted(text: str) -> list[str]:
    """Quoted spans of at least MIN_WORDS words (the example questions and sentences of a prompt). Every piece
    between two quote marks is taken, so one unpaired quote mark (a JSON fragment, "...") cannot hide the rest."""
    spans = [" ".join(s.split()) for s in text.split('"')[1:-1]]
    return [s for s in spans if len(s.split()) >= MIN_WORDS]


def prompt_texts(source: str) -> list[tuple[str, str]]:
    """(name, text) of every prompt in a module's source: the Signature classes' strings (instructions and field
    descriptions) and the Field descriptions of the module's pydantic models."""
    out: list[tuple[str, str]] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.ClassDef):
            continue
        bases = {getattr(b, "attr", getattr(b, "id", "")) for b in node.bases}
        if "Signature" in bases:
            texts = [n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        elif "BaseModel" in bases:
            texts = [k.value.value for n in ast.walk(node) if isinstance(n, ast.Call)
                     for k in n.keywords if k.arg in ("description", "desc") and isinstance(k.value, ast.Constant)]
        else:
            continue
        if texts:
            out.append((node.name, "\n".join(texts)))
    return out


def _read(path: Path) -> list[str]:
    return [json.loads(line)["question"] for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def question_sets() -> dict[str, list[str]]:
    sets = {f"guard/{f.stem}": _read(f) for f in sorted(GUARD_QUESTIONS.glob("*.jsonl"))}
    sets |= {f"webis/{f.stem}": _read(f) for f in sorted(WEBIS_QUESTIONS.glob("*.jsonl"))}
    return sets


def problems(sources: dict[str, str], sets: dict[str, list[str]]) -> list[str]:
    questions = [q for qs in sets.values() for q in qs]
    words, pairs = question_terms(questions)
    out: list[str] = []
    for mod, src in sources.items():
        for name, text in prompt_texts(src):
            hits = word_hits(text, words, pairs)
            if hits:
                out.append(f"{mod} {name}: question words {sorted(hits)}")
            for span in quoted(text):
                for q in questions:
                    if too_close(span, q):
                        jac, con, _ = similarity(span, q)
                        out.append(f"{mod} {name}: {span!r} is worded like {q!r} (jaccard {jac:.2f}, "
                                   f"containment {con:.2f})")
    return out


def _sets_or_skip() -> dict[str, list[str]]:
    sets = question_sets()
    if not any(k.startswith("webis/") for k in sets):
        pytest.skip("data submodule not checked out: no Webis question files")
    return sets


def test_prompt_examples_are_not_test_questions() -> None:
    sets = _sets_or_skip()
    sources = {m: (PKG / m).read_text(encoding="utf-8") for m in PROMPT_MODULES}
    got = problems(sources, sets)
    assert got == [], "prompt text overlaps the test questions:\n" + "\n".join(got)


def test_every_prompt_module_is_checked() -> None:
    """A new module with a Signature must be added to PROMPT_MODULES."""
    found = [str(f.relative_to(PKG)) for f in PKG.rglob("*.py") if not {"tests", "guard"} & set(f.relative_to(PKG).parts)
             and re.search(r"class \w+\(dspy\.Signature\)", f.read_text(encoding="utf-8"))]
    assert sorted(found) == sorted(PROMPT_MODULES)


def test_check_catches_the_old_copies() -> None:
    """Examples from the prompts before 8 Dec 2026 (renamed copies of practice and guard questions) are caught."""
    sets = _sets_or_skip()
    questions = [q for qs in sets.values() for q in qs]
    words, pairs = question_terms(questions)
    old = ["Does fine-tuning change MinoDense's recall on BeachNews, and is the change significant?",
           "Which of OrbitRank, MinoDense and SeaT5 has the highest MRR@10?",
           "Does drugA lead to a greater reduction in body weight than placebo?",
           "How does OrbitRank's nDCG@10 change as it is trained on more queries?"]
    for ex in old:
        assert any(too_close(ex, q) for q in questions) or word_hits(ex, words, pairs), ex
    assert any(too_close(old[0], q) for q in questions)          # p03 copy, by wording alone
    assert any(too_close(old[1], q) for q in questions)          # p04 copy (three candidates, "has the highest")
    assert any(too_close(old[2], q) for q in questions)          # guard p9 copy
    assert {"rank", "dense", "qa", "news"} <= word_hits("OrbitRank MinoDense SeaT5 CoralQA BeachNews", words,
                                                               pairs)


def test_thresholds_separate_independent_questions() -> None:
    """Questions of different sets (written independently) are never too close: the thresholds are not so low that
    any question form would trip them."""
    sets = question_sets()
    names = list(sets)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            for qa in sets[a]:
                for qb in sets[b]:
                    assert not too_close(qa, qb), (qa, qb, similarity(qa, qb))
