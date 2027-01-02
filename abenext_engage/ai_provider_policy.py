"""Provider selection metadata; no credential handling or network routing.

Keep the existing OpenAI runtime validator strict and separate.
"""
from abenext_engage.gemini_policy import MODELS as GEMINI_MODELS, VOICES as GEMINI_VOICES
from abenext_engage.ai_policy import FIELDS, MODELS, VOICES, validate_settings

CATALOG = (
    ("OpenAI", "Cloud API", "For chat and voice trials. Phone calls use Google Gemini."),
    ("Google Gemini", "Cloud / eligible free tier", "For phone calls, chat and voice trials. Free use depends on the model, your region and your Google account."),
    ("Ollama", "Local AI", "Runs on your own server. Your server administrator connects it first."),
    ("Anthropic Claude", "Cloud API", "For chat. Voice trials also need an ElevenLabs account."),
    ("Azure OpenAI", "Cloud / enterprise", "For voice trials with your own Azure deployment."),
    ("Deepgram", "Voice AI", "For voice trials in English."),
    ("ElevenLabs", "Voice AI", "Gives a voice to Claude, Ollama and custom AI in voice trials."),
    ("Custom AI Provider", "Custom", "Your own AI server. Your server administrator connects it first."),
)

PROVIDERS = tuple(entry[0] for entry in CATALOG)
PENDING = "Not configured"


def catalog():
    return [{"name": name, "category": category, "description": description,
             "adapter_available": name == "OpenAI",
             "configuration_available": name in ("OpenAI","Google Gemini"),
             "models": list(MODELS) if name == "OpenAI" else list(GEMINI_MODELS) if name == "Google Gemini" else [PENDING],
             "voices": list(VOICES) if name == "OpenAI" else list(GEMINI_VOICES) if name == "Google Gemini" else [PENDING]}
            for name, category, description in CATALOG]


def validate_preference(values):
    if not isinstance(values, dict) or set(values) != set(FIELDS):
        raise ValueError("Invalid AI configuration fields")
    provider = values["ai_provider"]
    if not isinstance(provider, str) or provider not in PROVIDERS:
        raise ValueError("Unknown AI provider")
    if provider == "OpenAI":
        return validate_settings(values)
    if provider == "Google Gemini" and values["realtime_model"] in GEMINI_MODELS and values["voice"] in GEMINI_VOICES:
        return dict(values)
    # Preserve earlier unconfigured preferences. No arbitrary endpoints or credentials.
    if values["realtime_model"] != PENDING or values["voice"] != PENDING:
        raise ValueError("Model and voice selection require a supported provider adapter")
    return dict(values)
