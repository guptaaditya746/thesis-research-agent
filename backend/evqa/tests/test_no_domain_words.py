"""No domain words in evqa's code (docs/design/evqa-protocol.md, rule 2).

All of evqa's code (every module outside tests/ and the guard fixture data under guard/; since 8 Dec 2026, not only
the pipeline steps spec, find, extract, answer) and the contracts the steps write must not know any field: no domain
word as a key, an enum value, a list entry, a regex, a name or a branch. Column names come from the model's reading of
the question and the papers.

Two checks:
1. Benchmark names (the made-up Webis papers' systems, collections, teams, tasks) appear nowhere in the pipeline
   source, prompts included: prompt examples must teach the form, not the generator's names.
2. Domain words appear in no code of the pipeline: identifiers (names, attributes, arguments, functions, classes) and
   string literals, except docstrings and the text of prompts (dspy.Signature classes and their field
   descriptions). Prompts are allowed field words because their examples must come from more than one field (since
   8 Dec 2026: fields no test set uses, checked by test_prompt_examples.py). Comments are not code.
Contract field names and Literal values of the pipeline's models are checked too.
"""
from __future__ import annotations

import ast
import re
import typing
from pathlib import Path

from pydantic import BaseModel

from evqa import contracts

PKG = Path(__file__).resolve().parents[1]
BENCHMARK_NAMES = ["QuillRank", "QuillDense", "LanternDense", "ForgeT5", "AshlarRank", "SableRank", "HarborQA",
                   "FenwickNews", "Tessera", "Marlow", "ArgSift", "Tidewater", "ClauseFind"]
DOMAIN_WORDS = ["depth", "tuning", "tuned", "phase", "dataset", "datasets", "dose", "doses", "dosage", "patient",
                "patients", "placebo", "drug", "drugs", "trial", "trials", "time_point", "timepoint", "week", "weeks",
                "patient_group", "population", "collection", "split", "medical", "medicine", "clinical"]
PIPELINE = ("spec", "find", "extract", "answer")
# Outside the pipeline steps, "split" and "dataset" name the benchmark's own practice/test split and its data/dataset
# folder (run configs, corpus, scoring), not a field's word; the steps themselves may not use them.
BENCHMARK_WORDS = {"split", "dataset", "datasets"}
# pipeline contracts (what the steps write); RunConfig (the benchmark's own practice/test split) and the scorer's text
# claim schema (TextClaim: eval side, mirrors thesis_scorer) are not pipeline data
PIPELINE_MODELS = ["Dimension", "Columns", "Setting", "SettingSet", "Link", "Name", "OpenPoint", "Spec", "Passage",
                   "FindHit", "StdValue", "Row", "AnswerRow", "BestGroup", "EffectEntry", "TrendSeries",
                   "PaperEntry", "Conflict", "CantTell", "Answer"]


def _files() -> list[Path]:
    """Every evqa module except the tests (and the guard fixture, which holds data, not code)."""
    return sorted(f for f in PKG.rglob("*.py") if not {"tests", "guard", "__pycache__"} & set(f.relative_to(PKG).parts))


def _words(text: str) -> set[str]:
    text = re.sub(r"\\[bBwWsSdD]", " ", text)                     # regex escapes: \bweeks?\b reads "weeks"
    parts = re.findall(r"[A-Za-z][a-z]*|[A-Z]+(?![a-z])", text)
    low = {p.lower() for p in parts}
    low |= {w.lower() for w in re.findall(r"[A-Za-z]+(?:_[A-Za-z]+)+", text)}   # snake_case keys as a whole
    return low


def _is_signature(node: ast.ClassDef) -> bool:
    return any((isinstance(b, ast.Attribute) and b.attr == "Signature") or (isinstance(b, ast.Name)
               and b.id == "Signature") for b in node.bases)


def _code_strings_and_names(tree: ast.AST) -> list[tuple[int, str]]:
    """(line, text) of every identifier and string literal that is code (module doc)."""
    skip: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and _is_signature(node):
            skip |= {id(n) for n in ast.walk(node) if isinstance(n, ast.Constant)}
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                skip.add(id(body[0].value))
        if isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) in (
                "InputField", "OutputField", "Field"):
            skip |= {id(k.value) for k in node.keywords if k.arg in ("desc", "description")}
    out: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip:
            out.append((line, node.value))
        elif isinstance(node, ast.Name):
            out.append((line, node.id))
        elif isinstance(node, ast.Attribute) and node.attr not in ("split", "rsplit", "splitlines"):
            out.append((line, node.attr))
        elif isinstance(node, ast.arg):
            out.append((line, node.arg))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.append((line, node.name))
        elif isinstance(node, ast.keyword) and node.arg:
            out.append((line, node.arg))
    return out


def test_no_benchmark_names_in_pipeline_source() -> None:
    hits = []
    for f in _files():
        text = f.read_text(encoding="utf-8")
        hits += [f"{f.relative_to(PKG)}: {n}" for n in BENCHMARK_NAMES if n.lower() in text.lower()]
    assert hits == [], "benchmark names in the pipeline source (prompts included): " + "; ".join(hits)


def test_no_domain_words_in_pipeline_code() -> None:
    hits = []
    for f in _files():
        in_steps = f.relative_to(PKG).parts[0] in PIPELINE
        bad = set(DOMAIN_WORDS) if in_steps else set(DOMAIN_WORDS) - BENCHMARK_WORDS
        for line, text in _code_strings_and_names(ast.parse(f.read_text(encoding="utf-8"))):
            found = sorted(_words(text) & bad)
            if found:
                hits.append(f"{f.relative_to(PKG)}:{line} {found} in {text[:60]!r}")
    assert hits == [], "domain words in evqa code:\n" + "\n".join(hits)


def test_no_domain_words_in_pipeline_contracts() -> None:
    bad = set(DOMAIN_WORDS)
    hits = []

    def literals(tp: object) -> list[str]:
        got = [a for a in typing.get_args(tp) if isinstance(a, str)] if typing.get_origin(tp) is typing.Literal else []
        return got + [x for a in typing.get_args(tp) for x in literals(a)]
    for name in PIPELINE_MODELS:
        model = getattr(contracts, name)
        assert issubclass(model, BaseModel)
        for field, info in model.model_fields.items():
            for text in [field, *literals(info.annotation)]:
                if _words(text) & bad:
                    hits.append(f"{name}.{field}: {text}")
    assert hits == [], "domain words in pipeline contract fields: " + "; ".join(hits)


def test_the_check_catches_a_domain_key() -> None:
    """The scanner finds a domain word used as a key, a list entry and a regex, and skips prompt text."""
    src = '''
import dspy, re
SLOTS = {"dose": 1}
X = re.compile(r"\\bweeks?\\b")
class P(dspy.Signature):
    """Example: placebo at week 24."""
    q: str = dspy.InputField(desc="the patient group")
'''
    got = {t for _, t in _code_strings_and_names(ast.parse(src)) if _words(t) & set(DOMAIN_WORDS)}
    assert got == {"dose", r"\bweeks?\b"}
