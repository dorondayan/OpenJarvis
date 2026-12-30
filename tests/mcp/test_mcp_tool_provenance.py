from __future__ import annotations

from dataclasses import dataclass, field

from openjarvis.mcp.loader import _tag_mcp_server


@dataclass
class _Spec:
    metadata: dict = field(default_factory=dict)


@dataclass
class _Tool:
    spec: _Spec


def test_server_provenance_is_attached_without_losing_existing_metadata():
    tool = _Tool(_Spec(metadata={"homeassistant": True, "custom": "kept"}))

    result = _tag_mcp_server([tool], "israel-transport")

    assert result == [tool]
    assert tool.spec.metadata == {
        "homeassistant": True,
        "custom": "kept",
        "mcp_server": "israel-transport",
    }


def test_empty_server_name_does_not_mutate_tool_metadata():
    tool = _Tool(_Spec(metadata={"custom": "kept"}))

    _tag_mcp_server([tool], "  ")

    assert tool.spec.metadata == {"custom": "kept"}
