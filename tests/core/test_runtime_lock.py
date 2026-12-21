from __future__ import annotations

import pytest

from openjarvis.core.runtime_lock import RuntimeLockBusy, acquire_runtime_lock


def test_runtime_lock_rejects_second_process(tmp_path):
    lock_path = tmp_path / "server.runtime.lock"
    first = acquire_runtime_lock(lock_path)
    try:
        with pytest.raises(RuntimeLockBusy):
            acquire_runtime_lock(lock_path)
    finally:
        first.close()


def test_runtime_lock_allows_restart_after_handle_close(tmp_path):
    lock_path = tmp_path / "server.runtime.lock"
    first = acquire_runtime_lock(lock_path)
    first.close()
    second = acquire_runtime_lock(lock_path)
    second.close()
