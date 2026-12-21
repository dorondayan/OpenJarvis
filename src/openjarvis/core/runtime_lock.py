"""Cross-process server runtime lock."""

from __future__ import annotations

import os
from pathlib import Path
from typing import IO


class RuntimeLockBusy(RuntimeError):
    """Another OpenJarvis server process owns the runtime lock."""


def acquire_runtime_lock(lock_path: Path | str) -> IO[bytes]:
    """Acquire a non-blocking advisory lock and keep the handle open."""
    path = Path(lock_path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+b")
    if os.name == "nt":
        import msvcrt

        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            handle.close()
            raise RuntimeLockBusy("another OpenJarvis server is already running") from exc
    else:
        import fcntl

        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            handle.close()
            raise RuntimeLockBusy("another OpenJarvis server is already running") from exc
    return handle
