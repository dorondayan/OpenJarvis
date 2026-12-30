"""Conservative request-scoped tool-schema selection.

Only narrows the schemas exposed to the model for confidently recognized
request domains. The ToolExecutor retains the complete tool registry,
so this module never changes execution availability or authorization.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence


@dataclass(frozen=True, slots=True)
class ToolContextSelection:
    """The model-facing tool subset and why it was selected."""

    tools: tuple[Any, ...]
    families: tuple[str, ...]
    mode: str
    total_count: int
    selected_count: int
    reason: str


# HA read intent is delegated to the existing policy classifier.
_HA_ACTION_MARKERS = (
    "turn on the light",
    "turn off the light",
    "turn on lights",
    "turn off lights",
    "switch on the light",
    "switch off the light",
    "turn on the air conditioner",
    "turn off the air conditioner",
    "turn on the ac",
    "turn off the ac",
    "set the thermostat",
    "set temperature to",
    "open the blinds",
    "close the blinds",
    "turn on the boiler",
    "turn off the boiler",
    "תדליק את האור",
    "תדליק את התאורה",
    "תדליק את האורות",
    "תדליק את המזגן",
    "תכבה את האור",
    "תכבה את התאורה",
    "תכבה את המזגן",
    "הפעל את המזגן",
    "תפעיל את המזגן",
    "תפתח את התריס",
    "תסגור את התריס",
    "תדליק את הדוד",
    "תכבה את הדוד",
)

_TRANSPORT_MARKERS = (
    "israel transit",
    "public transport",
    "public transportation",
    "public transit",
    "train station",
    "train schedule",
    "train timetable",
    "next train",
    "train to ",
    "train departure",
    "by train",
    "railway",
    "bus route",
    "bus stop",
    "bus timetable",
    "next bus",
    "bus schedule",
    "bus departure",
    "bus to ",
    "by bus",
    "תחבורה ציבורית",
    "תחבורה",
    "רכבת",
    "אוטובוס",
    "רב קו",
    "רב-קו",
    "תחנת אוטובוס",
    "תחנת רכבת",
    "לוח זמנים",
    "מתי יוצאת",
    "מתי מגיעה",
)

_WEATHER_MARKERS = (
    "weather",
    "weather forecast",
    "rain forecast",
    "temperature outside",
    "טמפרטורה בחוץ",
    "מזג האוויר",
    "תחזית",
    "יירד גשם",
    "ירד גשם",
    "כמה מעלות בחוץ",
)

# Mixed requests may need general-purpose capabilities in addition to a
# domain-specific tool family. In those cases retain every schema.
_CROSS_DOMAIN_MARKERS = (
    "search the web",
    "search online",
    "web search",
    "news",
    "sources",
    "source links",
    "calculate",
    "calculator",
    "compute",
    "python code",
    "run code",
    "file search",
    "read a file",
    "look up online",
    "find online",
    "search for sources",
    "browse the web",
    "google",
    "compare prices",
    "product recommendation",
    "תעשה חיפוש",
    "חפש בגוגל",
    "תחפש בגוגל",
    "גוגל",
    "בדוק באינטרנט",
    "תבדוק באינטרנט",
    "תחפש ברשת",
    "תחפש באינטרנט",
    "חדשות",
    "מקורות",
    "קישורים למקורות",
    "תחשב",
    "חשב לי",
    "תריץ קוד",
    "קובץ",
)


def _has_cross_domain_intent(query: str) -> bool:
    text = str(query or "").strip().lower()
    return any(marker in text for marker in _CROSS_DOMAIN_MARKERS)


def _spec(tool: Any) -> Any:
    return getattr(tool, "spec", None)


def _metadata(tool: Any) -> dict[str, Any]:
    value = getattr(_spec(tool), "metadata", None)
    return value if isinstance(value, dict) else {}


def _is_homeassistant_action_request(query: str) -> bool:
    text = str(query or "").strip().lower()
    return any(marker in text for marker in _HA_ACTION_MARKERS)


def _is_homeassistant_read_request(query: str) -> bool:
    """Delegate HA read classification to the existing safety-policy parser."""
    try:
        from openjarvis.smart_home.policy import looks_like_homeassistant_read

        return bool(looks_like_homeassistant_read(query))
    except Exception:
        # Selection must fail open when the policy classifier is unavailable.
        return False


def _is_read_only_homeassistant_tool(tool: Any) -> bool:
    """Keep tools visible when classification fails; otherwise require read-only."""
    try:
        from openjarvis.smart_home.policy import classify_homeassistant_tool

        return classify_homeassistant_tool(str(getattr(_spec(tool), "name", ""))) == "read"
    except Exception:
        return True


def _tool_family(tool: Any, family: str) -> bool:
    spec = _spec(tool)
    if spec is None:
        return False

    name = str(getattr(spec, "name", "") or "").strip().lower()
    category = str(getattr(spec, "category", "") or "").strip().lower()
    metadata = _metadata(tool)
    server = str(
        metadata.get("mcp_server") or metadata.get("server_name") or ""
    ).strip().lower()

    if family == "homeassistant":
        return bool(
            metadata.get("homeassistant") is True
            or server in {"homeassistant", "ha", "ha-mcp"}
            or name.startswith("ha_")
            or "homeassistant" in name
        )
    if family == "transport":
        return bool(
            "transport" in server
            or "transit" in server
            or "transport" in name
            or "transit" in name
            or category in {"transport", "transit"}
        )
    if family == "weather":
        return category == "weather" or name in {"weather", "get_weather"}
    return False


def _detect_families(query: str) -> tuple[str, ...]:
    text = str(query or "").strip().lower()
    if not text:
        return ()

    families: list[str] = []
    if (
        _is_homeassistant_read_request(text)
        or _is_homeassistant_action_request(text)
    ):
        families.append("homeassistant")
    if any(marker in text for marker in _TRANSPORT_MARKERS):
        families.append("transport")
    if any(marker in text for marker in _WEATHER_MARKERS):
        families.append("weather")
    return tuple(families)


def select_tool_context(
    query: str,
    tools: Sequence[Any],
) -> ToolContextSelection:
    """Return a conservative schema subset for a clearly recognized request.

    This only controls which schemas are sent to the model. All tools remain
    registered with ToolExecutor, and all existing governance checks still run.
    If a recognized family has no matching registered tool, selection fails
    open to the complete tool list.
    """
    available = tuple(tools)
    total = len(available)
    if not available:
        return ToolContextSelection((), (), "all", 0, 0, "no_tools")

    families = _detect_families(query)
    if not families:
        return ToolContextSelection(
            available, (), "all", total, total, "no_confident_intent"
        )
    if _has_cross_domain_intent(query):
        return ToolContextSelection(
            available, families, "all", total, total, "mixed_capability_intent"
        )

    selected: list[Any] = []
    represented: set[str] = set()
    ha_read_only = (
        "homeassistant" in families and _is_homeassistant_read_request(query)
    )
    for tool in available:
        metadata = _metadata(tool)
        always_include = metadata.get("context_always_include") is True
        matched = [family for family in families if _tool_family(tool, family)]
        if ha_read_only and "homeassistant" in matched:
            if _is_read_only_homeassistant_tool(tool):
                matched = ["homeassistant", *(
                    family for family in matched if family != "homeassistant"
                )]
            else:
                matched = [family for family in matched if family != "homeassistant"]
        if always_include or matched:
            selected.append(tool)
            represented.update(matched)

    # A partial match is unsafe: an unrecognized required domain may have
    # additional tools, so keep the full schema set instead.
    if represented != set(families):
        return ToolContextSelection(
            available, families, "all", total, total, "family_not_fully_available"
        )

    if len(selected) >= total:
        return ToolContextSelection(
            available, families, "all", total, total, "no_schema_reduction"
        )

    return ToolContextSelection(
        tuple(selected),
        families,
        "filtered",
        total,
        len(selected),
        (
            "read_only_homeassistant_request"
            if ha_read_only
            else "confident_domain_match"
        ),
    )


__all__ = ["ToolContextSelection", "select_tool_context"]