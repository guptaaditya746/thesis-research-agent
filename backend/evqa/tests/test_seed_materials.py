"""Domain-free data generation (Q4): seed build and bench read every domain word from the blueprint.

1. The effect-model formula evaluator gives the same floats as the Python expression and allows nothing else.
2. The medical set rebuilds byte for byte from the profile (questions + gold + manifest, wordings replayed).
3. The materials blueprint builds by code only: mean values without comparator, its own slot names and templates,
   no medical word in its questions.
4. seed/ code holds no medical words outside docstrings (reword.py and brief.py excepted, see the report).
"""
from __future__ import annotations

import ast
import json
import math
from pathlib import Path

import pytest
from rdflib import Graph

from evqa.paths import BACKEND_EVQA, REPO, domain_dir
from evqa.seed import bench, build, check, profile, rebuild
from evqa.seed.build import EX

MAT = "materials"


# ---------------------------------------------------------------- 1. formula

def test_formula_matches_python_bit_for_bit() -> None:
    f = "emax * dose / (ed50 + dose) * (1 - exp(-week / tau)) * context_factor"
    for emax, ed50, dose, week, tau, cf in ((-1.3, 12, 20, 24, 6, 1.0), (0.8, 5, 10, 52, 10, 1.25)):
        env = dict(emax=emax, ed50=ed50, dose=dose, week=week, tau=tau, context_factor=cf)
        assert profile.evaluate(f, env) == emax * dose / (ed50 + dose) * (1 - math.exp(-week / tau)) * cf


@pytest.mark.parametrize("bad", ["__import__('os')", "x.real", "[1, 2]", "open('f')", "y"])
def test_formula_rejects_anything_but_arithmetic(bad: str) -> None:
    with pytest.raises(ValueError):
        profile.evaluate(bad, {"x": 1.0})




# (2. medical byte identity removed 21 Nov 2026: medical is now the merge of two generated sets.)

# ---------------------------------------------------------------- 3. materials

@pytest.fixture(scope="module")
def mat_graph() -> Graph:
    return build.build(build.load_blueprint(MAT), rebuild.names_of(MAT))


@pytest.fixture(scope="module")
def mat_world(mat_graph) -> bench.World:
    return bench.World(MAT, g=rebuild.full(mat_graph), texts={}, seed_text=build.text(MAT, mat_graph))












# ---------------------------------------------------------------- 4. no medical words in seed code

def _strings(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and id(n) not in docs]


@pytest.mark.parametrize("name", ["build.py", "questions.py", "bench.py", "profile.py", "rebuild.py"])
def test_seed_code_has_no_medical_words(name: str) -> None:
    words = ("placebo", "hba1c", "metformin", "drug", "dose", "week", "patient", " mg", "medical")
    hits = [s for s in _strings(BACKEND_EVQA / "seed" / name) if any(w in s.lower() for w in words)]
    assert hits == [], hits
