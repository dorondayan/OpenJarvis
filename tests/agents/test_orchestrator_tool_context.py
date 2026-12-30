from __future__ import annotations

from typing import Any

from openjarvis.agents.orchestrator import OrchestratorAgent
from openjarvis.core.types import ToolResult
from openjarvis.tools._stubs import ToolSpec


class _Tool:
    def __init__(self, spec: ToolSpec) -> None:
        self.spec = spec
        self.tool_id = spec.name
        self.is_local = True

    def to_openai_function(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.spec.name,
                "description": self.spec.description,
                "parameters": self.spec.parameters,
            },
        }

    def execute(self, **params: Any) -> ToolResult:
        return ToolResult(tool_name=self.spec.name, content="ok", success=True)


class _Engine:
    engine_id = "test"

    def __init__(self, responses: list[dict[str, Any]] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self.responses = list(responses or [])

    def generate(
        self,
        messages: list[Any],
        *,
        model: str,
        temperature: float,
        max_tokens: int,
        **kwargs: Any,
    ) -> dict[str, Any]:
        self.calls.append({"messages": messages, **kwargs})
        if self.responses:
            return self.responses.pop(0)
        return {
            "content": "Weather is available.",
            "tool_calls": [],
            "finish_reason": "stop",
            "usage": {"prompt_tokens": 12, "completion_tokens": 4},
        }


def _tool(name: str, category: str = "", metadata: dict | None = None) -> _Tool:
    return _Tool(
        ToolSpec(
            name=name,
            description=f"Description for {name}",
            parameters={"type": "object", "properties": {}},
            category=category,
            metadata=metadata or {},
        )
    )


def test_orchestrator_sends_filtered_schemas_but_keeps_full_executor_registry():
    engine = _Engine()
    tools = [
        _tool("get_weather", "weather"),
        _tool("israel_transport_search", "transport"),
        _tool("web_search", "search"),
    ]
    agent = OrchestratorAgent(
        engine,
        "qwen3.5:4b",
        tools=tools,
        max_turns=1,
        temperature=0.0,
        max_tokens=32,
        system_prompt="You are Jarvis.",
        parallel_tools=False,
    )

    result = agent.run("What is the weather forecast in Tel Aviv?")

    sent = engine.calls[0]["tools"]
    assert [item["function"]["name"] for item in sent] == ["get_weather"]
    assert {spec.name for spec in agent._executor.available_tools()} == {
        "get_weather",
        "israel_transport_search",
        "web_search",
    }
    assert result.metadata["tool_context_mode"] == "filtered"
    assert result.metadata["tool_schemas_available"] == 3
    assert result.metadata["tool_schemas_sent"] == 1
    assert result.metadata["tool_context_families"] == ["weather"]


def test_orchestrator_keeps_all_schemas_for_unclassified_requests():
    engine = _Engine()
    tools = [
        _tool("get_weather", "weather"),
        _tool("israel_transport_search", "transport"),
        _tool("web_search", "search"),
    ]
    agent = OrchestratorAgent(
        engine,
        "qwen3.5:4b",
        tools=tools,
        max_turns=1,
        temperature=0.0,
        max_tokens=32,
        system_prompt="You are Jarvis.",
        parallel_tools=False,
    )

    result = agent.run("Explain how photosynthesis works.")

    sent = engine.calls[0]["tools"]
    assert {item["function"]["name"] for item in sent} == {
        "get_weather",
        "israel_transport_search",
        "web_search",
    }
    assert result.metadata["tool_context_mode"] == "all"


def test_continuation_usage_is_included_in_task_wide_token_totals():
    engine = _Engine(
        responses=[
            {
                "content": "The answer begins",
                "tool_calls": [],
                "finish_reason": "length",
                "usage": {
                    "prompt_tokens": 12,
                    "prompt_tokens_evaluated": 10,
                    "completion_tokens": 4,
                    "total_tokens": 16,
                    "prompt_tokens_cached": 0,
                    "prompt_tokens_estimated": 12,
                    "prompt_tokens_cache_known": True,
                    "prompt_tokens_source": "test",
                },
            },
            {
                "content": " and then finishes.",
                "tool_calls": [],
                "finish_reason": "stop",
                "usage": {
                    "prompt_tokens": 7,
                    "prompt_tokens_evaluated": 3,
                    "completion_tokens": 2,
                    "total_tokens": 9,
                    "prompt_tokens_cached": 0,
                    "prompt_tokens_estimated": 7,
                    "prompt_tokens_cache_known": True,
                    "prompt_tokens_source": "test",
                },
            },
        ]
    )
    agent = OrchestratorAgent(
        engine,
        "qwen3.5:4b",
        tools=[_tool("get_weather", "weather")],
        max_turns=1,
        temperature=0.0,
        max_tokens=32,
        system_prompt="You are Jarvis.",
        parallel_tools=False,
    )

    result = agent.run("What is the weather forecast in Tel Aviv?")

    assert len(engine.calls) == 2
    assert result.metadata["prompt_tokens"] == 19
    assert result.metadata["prompt_tokens_evaluated"] == 13
    assert result.metadata["prompt_tokens_cached"] == 0
    assert result.metadata["prompt_tokens_estimated"] == 19
    assert result.metadata["prompt_cache_metrics_complete"] is True
    assert result.metadata["completion_tokens"] == 6
    assert result.metadata["total_tokens"] == 25
    assert result.metadata["inference_calls"] == 2
