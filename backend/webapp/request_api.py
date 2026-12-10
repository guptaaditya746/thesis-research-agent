"""/api/requests: the "New papers" form. A request names one research line of three papers and gives question +
answer pairs (services/paper-factory/src/paperfactory/grow/request.py). This module only checks and saves a form:

    GET  /api/requests          {folder, measures, types, shapes, depths, saved: [the saved forms]}
    POST /api/requests/check    {"request": {...}, "save": false, "overwrite": false}
                                -> {ok, problems, message, papers, pins, saved}

The check is the grower's own, in two steps, and plans only (no model call, no paper is written):
1. `request.validate(form)`: problems with the form itself (names, measures, question types, answer ranges);
2. `world.build(seed=SEED, lines=0, requests=(form,))`: code plans a world that holds this one line, fixes every
   answer in it and recomputes each one (`request.check`). A clash raises ValueError, which becomes `problems`.
With no problems `message` is "all N answers hold" and `papers` lists the three planned papers. The grower checks
the form again when it plans the whole corpus (other lines can move a value).

`save` writes the form to data/seed/grow50/requests/<id>.json, only after the check passed; an existing file is
kept unless `overwrite` is true (409). The POST is guarded like every write (webapp/guard.py: loopback clients).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from evqa import paths
from evqa.paths import REPO

from .ask_job import write_json
from .paper_api import _load_grow

cli, world_, _write = _load_grow()
from paperfactory.grow import request as request_  # noqa: E402 - the package is put on sys.modules by _load_grow

REQUESTS = paths.SEED / "grow50" / "requests"     # module variables so tests can monkeypatch them
SEED = 11                                         # the default of `python -m paperfactory.grow write`
DEPTHS = (50, 100, 200)

Name = Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)]

router = APIRouter(prefix="/requests")


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Name
    question: Text
    system: Name | None = None
    vs: Name | None = None
    on: Name | None = None
    measure: Name | None = None
    setting: Name | None = None
    above: float | None = None
    answer: Name | float | list[Name] | None = None


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[a-z0-9][a-z0-9\-]{0,39}$")]
    method: Name
    followup: Name
    benchmarks: list[Name] = Field(max_length=6)
    baselines: list[Name] = Field(max_length=6)
    measures: list[Name] = Field(max_length=6)
    depth: int = 100
    year: int | None = Field(default=None, ge=1990, le=2100)
    notes: Text = ""
    questions: list[Question] = Field(max_length=40)


class CheckIn(BaseModel):
    request: Form
    save: bool = False
    overwrite: bool = False


def as_request(form: Form) -> dict[str, Any]:
    """The form as request.py reads it: no empty optional fields, a numeric answer as text ("0.512")."""
    r = form.model_dump(exclude_none=True)
    if not r["notes"]:
        del r["notes"]
    for q in r["questions"]:
        if isinstance(q.get("answer"), float):
            q["answer"] = f"{q['answer']:.3f}"
    return r


def own_problems(r: dict[str, Any]) -> list[str]:
    """What request.validate does not look at but the planner needs: every name once, every question with a text."""
    bad = []
    names = [*r["benchmarks"], *r["baselines"], r["method"], r["followup"]]
    if any(not n for n in names):
        bad.append("every benchmark, baseline and method needs a name")
    twice = sorted({n for n in names if n and [x.lower() for x in names].count(n.lower()) > 1})
    if twice:
        bad.append(f"each name may be used once: {', '.join(twice)}")
    if len(set(r["measures"])) != len(r["measures"]):
        bad.append("give two different measures")
    bad += [f"question {i}: the question text is empty" for i, q in enumerate(r["questions"], 1) if not q["question"]]
    need = {"lookup": ("system",), "difference": ("system", "vs"), "trend": ("system",), "list": ("above",)}
    bad += [f"question {i}: a {q['type']} question needs '{k}'" for i, q in enumerate(r["questions"], 1)
            for k in need.get(q["type"], ()) if k not in q]
    return bad


def plan(r: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    """(problems, what was planned). Plans the world of this one request; nothing is written."""
    bad = request_.validate(r) + own_problems(r)
    if bad:
        return bad, {}
    try:
        w = world_.build(seed=SEED, lines=0, avoid=cli.old_names(more=True), requests=(r,))
    except ValueError as e:
        text = str(e).removeprefix(f"request {r['id']}: ")
        if text.startswith("the answers clash: "):
            return [f"answer clash: {p}" for p in text.removeprefix("the answers clash: ").split("; ")], {}
        return [text], {}
    except Exception as e:  # noqa: BLE001 - a form the planner cannot handle is a problem to show, not a 500
        return [f"the planner could not use this form ({type(e).__name__}: {e})"[:300]], {}
    line = next(x for x in w.lines if x.get("user"))
    return [], {"papers": [{"id": pid, "title": p["title"], "type": p["type"]} for pid, p in w.papers.items()],
                "pins": len(line.get("pins") or {}), "checked": line.get("checked", 0)}


@router.get("", tags=["requests"])
def saved() -> dict[str, Any]:
    forms = []
    for f in sorted(REQUESTS.glob("*.json")) if REQUESTS.is_dir() else []:
        try:
            forms.append(json.loads(f.read_text(encoding="utf-8")))
        except ValueError:
            continue
    return {"folder": str(REQUESTS.relative_to(REPO)) if REQUESTS.is_relative_to(REPO) else str(REQUESTS),
            "measures": sorted(request_.MEASURES), "types": ["lookup", "difference", "best", "trend", "list"],
            "shapes": sorted(request_.SHAPES), "depths": list(DEPTHS), "saved": forms}


@router.post("/check", tags=["requests"])
def check(body: CheckIn) -> dict[str, Any]:
    r = as_request(body.request)
    problems, planned = plan(r)
    out: dict[str, Any] = {"ok": not problems, "problems": problems, "papers": planned.get("papers", []),
                           "pins": planned.get("pins", 0), "saved": None,
                           "message": f"{len(problems)} problem{'s' * (len(problems) != 1)}" if problems else
                           f"all {planned['checked']} answers hold"}
    if body.save and not problems:
        file: Path = REQUESTS / f"{r['id']}.json"
        if file.exists() and not body.overwrite:
            raise HTTPException(409, f"a form named {r['id']} is already saved; save again to replace it")
        write_json(file, r)
        out["saved"] = str(file.relative_to(REPO)) if file.is_relative_to(REPO) else str(file)
    return out
