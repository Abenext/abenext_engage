"""Non-secret workspace preferences and explicit development readiness inventory."""
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from abenext_engage.e2_policy import text_value

SETTINGS_FIELDS = ("workspace_name", "default_language", "default_timezone")
DEFAULTS = {"workspace_name":"Abenext Engage","default_language":"English","default_timezone":"UTC"}
DOCTYPES = [
  "ABX Engage Call Log",
  "ABX Engage Voice Provider",
  "ABX Engage Agent",
  "ABX Engage Contact",
  "ABX Engage Call Review",
  "ABX Engage Commitment",
  "ABX Engage Follow Up",
  "ABX Engage Automation Rule",
  "ABX Engage Knowledge",
  "ABX Engage Conversation",
  "ABX Engage Plan Draft",
  "ABX Engage Settings",
  "ABX Engage AI Settings",
  "ABX Engage Execution"
]
ROUTES = [
  [
    "engage",
    "id=\"hero-title\""
  ],
  [
    "engage_providers",
    "id=\"provider-list-body\""
  ],
  ["engage_provider_setup", "id=\"provider-cancel-new\""],
  [
    "engage_agents",
    "id=\"agent-list-body\""
  ],
  ["engage_agent_setup", "id=\"agent-back-link\""],
  [
    "engage_studio",
    "id=\"studio-agent\""
  ],
  [
    "engage_history",
    "id=\"call-history\""
  ],
  [
    "engage_contacts",
    "data-e2-kind=\"contacts\""
  ],
  [
    "engage_reviews",
    "data-e2-kind=\"reviews\""
  ],
  [
    "engage_commitments",
    "data-e2-kind=\"commitments\""
  ],
  [
    "engage_followups",
    "data-e2-kind=\"followups\""
  ],
  [
    "engage_automation",
    "data-e3-page=\"rules\""
  ],
  [
    "engage_queue",
    "data-e3-page=\"queue\""
  ],
  [
    "engage_knowledge",
    "data-e4-page=\"knowledge\""
  ],
  [
    "engage_chat",
    "data-e4-page=\"chat\""
  ],
  [
    "engage_conversations",
    "data-e4-page=\"history\""
  ],
  [
    "engage_reports",
    "data-e5-page=\"reports\""
  ],
  [
    "engage_billing",
    "data-e5-page=\"billing\""
  ],
  [
    "engage_plans",
    "data-e5-page=\"plans\""
  ],
  [
    "engage_licensing",
    "id=\"engage-licensing\""
  ],
  [
    "engage_settings",
    "id=\"e6-settings\""
  ],
  [
    "engage_onboarding",
    "id=\"e6-readiness\""
  ],
  ["engage_ai_settings", "id=\"ai-settings\""],
  ["engage_execution", "id=\"execution-monitor\""]
]


def validate_settings(values):
    if not isinstance(values,dict) or set(values) != set(SETTINGS_FIELDS):
        raise ValueError("Invalid settings fields")
    name=text_value(values["workspace_name"],100,True)
    zone=text_value(values["default_timezone"],100,True)
    language=values["default_language"]
    if language not in ("English","Urdu","English + Urdu"):
        raise ValueError("Invalid default language")
    try:
        ZoneInfo(zone)
    except (ZoneInfoNotFoundError,ValueError) as exc:
        raise ValueError("Use an IANA timezone, e.g. Asia/Karachi") from exc
    return {"workspace_name":name,"default_language":language,"default_timezone":zone}
