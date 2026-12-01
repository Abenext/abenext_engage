"""Validate site-local speech/LLM pair, with no arbitrary network routing."""
import re

SPEECH_MODELS=("eleven_multilingual_v2","eleven_flash_v2_5","eleven_turbo_v2_5")

def validate_pair(claude,speech,language):
    if language!="English":
        raise ValueError("English preview only")
    if not re.fullmatch(r"claude-[A-Za-z0-9_.-]{1,113}",claude["model"]):
        raise ValueError("Claude model identifier required")
    if speech["model"] not in SPEECH_MODELS or not re.fullmatch(r"[A-Za-z0-9]{10,64}",speech["voice"]):
        raise ValueError("Supported ElevenLabs speech model and voice ID required")
    for profile in (claude,speech):
        if not re.fullmatch(r"[!-~]{8,1024}",profile["key"]) or profile["endpoint"]:
            raise ValueError("Fixed-origin account required")
    return {"claude_key":claude["key"],"claude_model":claude["model"],"speech_key":speech["key"],"speech_model":speech["model"],"speech_voice":speech["voice"]}
