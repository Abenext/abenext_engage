"""Non-secret workspace preferences and explicit development readiness inventory."""
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from urllib.parse import urlsplit
import re
from abenext_engage.e2_policy import text_value

PROFILE_FIELDS = ("company_name", "company_website", "company_country", "support_email")
SETTINGS_FIELDS = ("workspace_name", "default_language", "default_timezone", *PROFILE_FIELDS)
DEFAULTS = {"workspace_name":"Abenext Engage","default_language":"English","default_timezone":"UTC", **dict.fromkeys(PROFILE_FIELDS,"")}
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
    if not isinstance(values,dict) or (set(values)-set(SETTINGS_FIELDS) or not {"workspace_name","default_language","default_timezone"} <= set(values)):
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
    profile={k:text_value(values.get(k),limit,False) for k,limit in (("company_name",100),("company_website",200),("company_country",100),("support_email",140))}
    if profile["company_website"]:
        url=urlsplit(profile["company_website"])
        if url.scheme not in ("https","http") or not url.hostname or url.username or url.password or any(c.isspace() for c in profile["company_website"]):
            raise ValueError("Enter a valid public website URL")
    if profile["support_email"] and not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+",profile["support_email"]):
        raise ValueError("Enter a valid support email")
    return {"workspace_name":name,"default_language":language,"default_timezone":zone,**profile}


# Asset identity follows actual public source, even for same-version fixes.
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

@lru_cache(maxsize=8)
def _asset_hash(version, files):
    digest=sha256(version.encode("utf-8"))
    for filename, _, _ in files:
        path=Path(filename)
        digest.update(path.name.encode("utf-8")+b"\0")
        digest.update(sha256(path.read_bytes()).digest())
    return digest.hexdigest()[:24]

def asset_revision(root=None):
    from abenext_engage import __version__
    public=Path(root) if root is not None else Path(__file__).resolve().parent/"public"
    files=[]
    for path in sorted(public.iterdir()):
        if path.suffix in (".js",".css") and path.is_file():
            st=path.stat()
            files.append((str(path),st.st_mtime_ns,st.st_size))
    if not files:
        raise RuntimeError("Missing Engage assets")
    return _asset_hash(__version__,tuple(files))

def release_version(value):
    if not isinstance(value,str) or not re.fullmatch(r"v?(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})",value):
        raise ValueError("Stable version required")
    return tuple(int(part) for part in value.lstrip("v").split("."))

def release_summary(payload, installed):
    current=release_version(installed)
    if not isinstance(payload,dict) or payload.get("draft") is not False or payload.get("prerelease") is not False:
        raise ValueError("Published stable release required")
    latest=release_version(payload.get("tag_name"))
    return {"installed_version":installed,"latest_version":".".join(map(str,latest)),
            "state":"update_available" if latest>current else "current" if latest==current else "development_ahead",
            "automatic_install":False}
