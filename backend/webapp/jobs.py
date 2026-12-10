"""Background jobs of the web app (the Generate and Run systems pages): start a command in its own process group,
ask whether it still runs, stop it, read the end of its log.

A job outlives the request that started it and, because it has its own session, also a restart of the server: what
is known about it is a small JSON file its API writes (pid, start time) plus the files the job itself writes. `alive`
therefore does not trust a pid alone: the process must still carry `marker` (the job id) in its command line.
The tests replace `start`, `alive` and `stop`; nothing here calls a model.
"""
from __future__ import annotations

import os
import signal
import subprocess
from pathlib import Path

from .ask_job import scrub

_procs: dict[int, subprocess.Popen] = {}          # jobs started by this server process, kept so they are reaped


def start(cmd: list[str], cwd: Path, log: Path, env: dict[str, str] | None = None) -> int:
    """Run `cmd` detached (own session = own process group), output appended to `log`. Returns its pid."""
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("ab") as out:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                start_new_session=True)
    _procs[proc.pid] = proc
    return proc.pid


def alive(pid: int | None, marker: str) -> bool:
    if not pid:
        return False
    proc = _procs.get(pid)
    if proc is not None and proc.poll() is not None:
        return False
    try:
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
    except OSError:
        return False
    return marker in cmdline


def stop(pid: int | None, marker: str) -> bool:
    """SIGTERM to the job's whole process group (the command and everything it started). False: it was not running."""
    if not alive(pid, marker):
        return False
    try:
        os.killpg(int(pid), signal.SIGTERM)       # type: ignore[arg-type]
    except (ProcessLookupError, PermissionError):
        return False
    return True


def tail(log: Path, lines: int = 25, max_bytes: int = 16_000) -> list[str]:
    """The last lines of a log, with anything that looks like a key or token hidden."""
    try:
        with log.open("rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - max_bytes))
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    return [scrub(line)[:400] for line in text.splitlines()[-lines:]]
