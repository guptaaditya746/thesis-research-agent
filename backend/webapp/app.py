"""The FastAPI backend: `webapp.app:create_app()`.

What the web UI (frontend/) calls:
- /api/kgbench (kgbench_api.py): the collections of `paperfactory.kgbench` with their papers, questions, private
  gold and the evaluation of N and PaperQA2. Files only.
- /api/generate (generate_api.py): start the generator on a research idea as a background job, and its progress.
- /api/systems (systems_api.py): run N and PaperQA2 on collections and score them as a background job, and its
  progress.
- /api/health.
Kept for tests and scripts, not called by the UI: /api/evqa (evqa_runs_api.py, evqa_papers_api.py, evqa_ask_api.py:
the older fixed pipeline). The built frontend (frontend/dist) is served at / with every other path falling back to
index.html (client-side routes), when that directory exists.

No authentication: it binds to 127.0.0.1 and is reached through an SSH tunnel; webapp/guard.py answers only
loopback Host names (DNS rebinding) and takes a write only from a loopback client.
"""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .evqa_ask_api import router as evqa_ask_router
from .evqa_papers_api import router as evqa_papers_router
from .evqa_runs_api import router as evqa_runs_router
from .generate_api import router as generate_router
from .guard import Guard
from .kgbench_api import router as kgbench_router
from .systems_api import router as systems_router
from .settings import Settings


class Health(BaseModel):
    ok: bool
    version: str


def app_version() -> str:
    try:
        return version("thesis-agent")
    except PackageNotFoundError:
        return "0"


def create_app(settings: Settings | None = None) -> FastAPI:
    s = settings or Settings()
    app = FastAPI(title="Thesis: research agent", version=app_version(),
                  description="kgbench collections and their evaluation, the generator job and the answering-system runs.")
    app.state.settings = s
    app.add_middleware(Guard, allowed_hosts=s.hosts, write_clients=s.writers)  # webapp/guard.py
    app.include_router(health_router(), prefix="/api")
    for router in (evqa_runs_router, evqa_papers_router, evqa_ask_router, kgbench_router, generate_router, systems_router):
        app.include_router(router, prefix="/api")
    if s.web_dist.is_dir():
        add_frontend(app, s.web_dist)
    return app


def health_router() -> APIRouter:
    api = APIRouter(generate_unique_id_function=lambda route: route.name)

    @api.get("/health", response_model=Health, tags=["app"])
    def health() -> Health:
        return Health(ok=True, version=app_version())

    return api


def add_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built frontend: files from dist/, any other path (a client route) as index.html."""
    root = dist.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, f"no such API endpoint: /{path}")
        target = (root / path).resolve() if path else root / "index.html"
        if target.is_relative_to(root) and target.is_file():
            return FileResponse(target)
        index = root / "index.html"
        if not index.is_file():
            raise HTTPException(404, "the frontend is not built (frontend/dist/index.html missing)")
        return FileResponse(index)
