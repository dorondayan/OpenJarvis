from __future__ import annotations

from dataclasses import dataclass, field

from openjarvis.agents.tool_context import select_tool_context


@dataclass
class _Spec:
    name: str
    category: str = ""
    metadata: dict = field(default_factory=dict)


@dataclass
class _Tool:
    spec: _Spec


def _tools() -> list[_Tool]:
    return [
        _Tool(_Spec("ha_search", metadata={"homeassistant": True})),
        _Tool(_Spec("ha_call_read_tool", metadata={"homeassistant": True})),
        _Tool(_Spec("ha_call_write_tool", metadata={"homeassistant": True})),
        _Tool(_Spec("israel_transport_search", category="transport")),
        _Tool(_Spec("get_weather", category="weather")),
        _Tool(_Spec("web_search", category="search")),
        _Tool(_Spec("calculator", category="utility")),
    ]


def test_unknown_or_general_request_keeps_all_tool_schemas():
    tools = _tools()

    result = select_tool_context("Explain why the sky is blue.", tools)

    assert result.mode == "all"
    assert result.reason == "no_confident_intent"
    assert result.tools == tuple(tools)
    assert result.selected_count == result.total_count


def test_hebrew_home_assistant_request_selects_only_ha_schemas():
    tools = _tools()

    result = select_tool_context("תדליק את התאורה בסלון", tools)

    assert result.mode == "filtered"
    assert result.families == ("homeassistant",)
    assert [tool.spec.name for tool in result.tools] == [
        "ha_search",
        "ha_call_read_tool",
        "ha_call_write_tool",
    ]


def test_entity_id_selects_home_assistant_schemas():
    tools = _tools()

    result = select_tool_context("Read light.kitchen_main state", tools)

    assert result.mode == "filtered"
    assert result.families == ("homeassistant",)


def test_transport_request_selects_transport_schemas():
    tools = _tools()

    result = select_tool_context("מתי יוצאת הרכבת הבאה לחיפה?", tools)

    assert result.mode == "filtered"
    assert result.families == ("transport",)
    assert [tool.spec.name for tool in result.tools] == [
        "israel_transport_search"
    ]


def test_weather_request_selects_weather_schema():
    tools = _tools()

    result = select_tool_context("What is the weather forecast in Tel Aviv?", tools)

    assert result.mode == "filtered"
    assert result.families == ("weather",)
    assert [tool.spec.name for tool in result.tools] == ["get_weather"]


def test_compound_request_unions_all_detected_families():
    tools = _tools()

    result = select_tool_context(
        "Check the weather and find a train timetable.",
        tools,
    )

    assert result.mode == "filtered"
    assert result.families == ("transport", "weather")
    assert [tool.spec.name for tool in result.tools] == [
        "israel_transport_search",
        "get_weather",
    ]


def test_missing_tool_family_fails_open_to_all_schemas():
    tools = [
        _Tool(_Spec("ha_search", metadata={"homeassistant": True})),
        _Tool(_Spec("web_search", category="search")),
    ]

    result = select_tool_context("What is the next train timetable to Haifa?", tools)

    assert result.mode == "all"
    assert result.reason == "family_not_fully_available"
    assert result.tools == tuple(tools)


def test_explicit_always_include_metadata_is_preserved():
    tools = _tools()
    tools.append(
        _Tool(_Spec("safety_status", metadata={"context_always_include": True}))
    )

    result = select_tool_context("What is the weather forecast?", tools)

    assert "safety_status" in [tool.spec.name for tool in result.tools]
    assert "get_weather" in [tool.spec.name for tool in result.tools]
    assert result.mode == "filtered"


def test_tool_selection_never_mutates_available_tools():
    tools = _tools()
    original = tuple(tools)

    select_tool_context("מתי יוצאת הרכבת?", tools)

    assert tuple(tools) == original
    assert len(tools) == 7


def test_ambiguous_use_of_train_does_not_hide_other_tools():
    tools = _tools()

    result = select_tool_context("Train a small neural network and explain it.", tools)

    assert result.mode == "all"
    assert result.reason == "no_confident_intent"


def test_non_weather_forecast_does_not_hide_other_tools():
    tools = _tools()

    result = select_tool_context("Prepare a financial forecast for next year.", tools)

    assert result.mode == "all"
    assert result.reason == "no_confident_intent"


def test_mixed_transport_and_web_search_intent_keeps_all_tools():
    tools = _tools()

    result = select_tool_context(
        "Find the next train timetable and search the web for service alerts.",
        tools,
    )

    assert result.mode == "all"
    assert result.reason == "mixed_capability_intent"


def test_mixed_weather_and_calculation_intent_keeps_all_tools():
    tools = _tools()

    result = select_tool_context(
        "Check the weather and calculate whether the commute is worthwhile.",
        tools,
    )

    assert result.mode == "all"
    assert result.reason == "mixed_capability_intent"


def test_unrelated_turn_on_request_does_not_select_home_assistant():
    tools = _tools()

    result = select_tool_context("Turn on the computer and open my editor.", tools)

    assert result.mode == "all"
    assert result.reason == "no_confident_intent"



def test_read_only_homeassistant_request_hides_mutation_schemas():
    tools = _tools()
    tools.append(
        _Tool(_Spec("ha_call_delete_tool", metadata={"homeassistant": True}))
    )

    result = select_tool_context("מה דולק בבית עכשיו?", tools)

    assert result.mode == "filtered"
    assert result.reason == "read_only_homeassistant_request"
    assert [tool.spec.name for tool in result.tools] == [
        "ha_search",
        "ha_call_read_tool",
    ]


def test_homeassistant_action_keeps_mutation_schemas_available():
    tools = _tools()
    tools.append(
        _Tool(_Spec("ha_call_delete_tool", metadata={"homeassistant": True}))
    )

    result = select_tool_context("תדליק את התאורה בסלון", tools)

    assert result.mode == "filtered"
    assert result.reason == "confident_domain_match"
    assert "ha_call_write_tool" in [tool.spec.name for tool in result.tools]
    assert "ha_call_delete_tool" in [tool.spec.name for tool in result.tools]



def test_air_conditioner_purchase_query_keeps_general_tools():
    tools = _tools()

    result = select_tool_context(
        "Recommend an air conditioner for a small apartment.",
        tools,
    )

    assert result.mode == "all"
    assert result.reason == "no_confident_intent"


def test_explicit_air_conditioner_action_selects_homeassistant():
    tools = _tools()

    result = select_tool_context("תדליק את המזגן בסלון", tools)

    assert result.mode == "filtered"
    assert result.families == ("homeassistant",)
    assert "ha_call_write_tool" in [tool.spec.name for tool in result.tools]



def test_homeassistant_configuration_question_keeps_general_schemas():
    tools = _tools()

    result = select_tool_context(
        "How do I configure Home Assistant integrations?",
        tools,
    )

    assert result.mode == "all"
    assert result.reason == "no_confident_intent"



def test_ha_request_combined_with_google_search_keeps_all_tools():
    tools = _tools()

    result = select_tool_context(
        "תדליק את האור ותחפש בגוגל למה הוא לא נדלק.",
        tools,
    )

    assert result.mode == "all"
    assert result.reason == "mixed_capability_intent"
