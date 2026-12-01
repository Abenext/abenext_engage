"""Provider-neutral draft validation. No AI or telephony integration."""
import re

LANGUAGES = ("English", "Urdu", "English + Urdu")


def validate_draft(agent_name, language, greeting, instructions):
    result = {}
    for key, value, limit in (("agent_name", agent_name, 100),
                              ("greeting", greeting, 500),
                              ("instructions", instructions, 4000)):
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError("Invalid " + key)
        if any(ch in value for ch in "<>\x00"):
            raise ValueError("Plain text only")
        result[key] = value.strip()
    if language not in LANGUAGES:
        raise ValueError("Invalid language")
    result["language"] = language
    result["status"] = "Draft"
    return result


def valid_id(name):
    return isinstance(name, str) and bool(re.fullmatch(r"[A-Za-z0-9]{10,32}", name))
