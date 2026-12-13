"""Identifica mediul si sursele exacte ale unei serii de masuratori."""

from datetime import datetime, timezone
import hashlib
from pathlib import Path
import platform
import sqlite3
import subprocess
from uuid import uuid4


def capture(files: list[str]) -> dict:
    root = Path(__file__).resolve().parents[1]
    result = dict(
        run_id=uuid4().hex, started_utc=datetime.now(timezone.utc).isoformat(),
        python=platform.python_version(), sqlite=sqlite3.sqlite_version,
        platform=platform.platform(),
        source_sha256={name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in files},
    )
    try:
        result["commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL,
        ).strip()
        result["worktree_dirty"] = bool(subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=root, text=True, stderr=subprocess.DEVNULL,
        ).strip())
    except (OSError, subprocess.CalledProcessError):
        result.update(commit="", worktree_dirty=None)
    return result
