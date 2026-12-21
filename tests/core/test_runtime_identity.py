from __future__ import annotations

from openjarvis.core.runtime_identity import build_runtime_identity


def test_runtime_identity_reports_loaded_critical_modules():
    identity = build_runtime_identity()
    assert "openjarvis.server.channel_bridge" in identity["modules"]
    assert "openjarvis.server.session_store" in identity["modules"]
    assert "openjarvis.channels.telegram" in identity["modules"]
    assert identity["source_sha256"]["openjarvis.server.channel_bridge"]
