"""Read-only runtime identity helpers for diagnostics."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return ""


def build_runtime_identity() -> dict[str, Any]:
    """Return secret-free build and loaded-module identity information."""
    try:
        import openjarvis

        package_version = str(getattr(openjarvis, "__version__", "") or "")
    except Exception:
        package_version = ""

    repo_root = Path(__file__).resolve().parents[3]
    git_head = ""
    git_branch = ""
    try:
        head = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if head.returncode == 0:
            git_head = head.stdout.strip()
        branch = subprocess.run(
            ["git", "-C", str(repo_root), "branch", "--show-current"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if branch.returncode == 0:
            git_branch = branch.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass

    modules: dict[str, str] = {}
    source_hashes: dict[str, str] = {}
    for name in (
        "openjarvis.channels.telegram",
        "openjarvis.server.channel_bridge",
        "openjarvis.server.session_store",
        "openjarvis.cli.serve",
    ):
        try:
            module = __import__(name, fromlist=["*"])
            path = str(getattr(module, "__file__", "") or "")
            if path:
                modules[name] = path
                source_hashes[name] = _sha256(Path(path))
        except Exception:
            continue

    return {
        "package_version": package_version,
        "git_head": git_head,
        "git_branch": git_branch,
        "modules": modules,
        "source_sha256": source_hashes,
    }
