"""Provider-neutral draft validation. No AI or telephony integration."""
import re

LANGUAGES = ("English", "Urdu", "English + Urdu")


def validate_draft(agent_name, language, greeting, instructions, voice_country=None,
                   custom_country=None, voice_provider=None, custom_provider=None):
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
    result.update(validate_voice_selection(voice_country, custom_country, voice_provider, custom_provider))
    result["status"] = "Draft"
    return result


def valid_id(name):
    return isinstance(name, str) and bool(re.fullmatch(r"[A-Za-z0-9]{10,32}", name))


COUNTRIES = ("", "Pakistan", "United Kingdom", "United States", "Other")
PROVIDERS = {
    "": ("",),
    "Pakistan": ("", "Zong", "Custom SIP / PBX", "Other"),
    "United Kingdom": ("", "Twilio", "Custom SIP / PBX", "Other"),
    "United States": ("", "Twilio", "Custom SIP / PBX", "Other"),
    "Other": ("", "Twilio", "Custom SIP / PBX", "Other"),
}


def selection_label(value, field):
    if not isinstance(value, str) or not value.strip() or len(value) > 100:
        raise ValueError("Invalid " + field)
    if any(ch in value for ch in "<>\x00\r\n"):
        raise ValueError("Plain text label only")
    return value.strip()


def validate_voice_selection(country, other_country, provider, other_provider):
    # Labels are preferences, not verified availability or executable routes.
    country = "" if country is None else country
    provider = "" if provider is None else provider
    if not isinstance(country, str) or country not in COUNTRIES:
        raise ValueError("Invalid voice country")
    if not isinstance(provider, str) or provider not in PROVIDERS[country]:
        raise ValueError("Invalid voice provider for country")
    return {
        "voice_country": country,
        "custom_country": selection_label(other_country, "custom country") if country == "Other" else "",
        "voice_provider": provider,
        "custom_provider": selection_label(other_provider, "custom provider") if provider == "Other" else "",
    }
