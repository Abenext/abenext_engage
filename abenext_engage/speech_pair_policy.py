"""Validate site-local speech/LLM pair, with no arbitrary network routing."""
import re

SPEECH_MODELS=("eleven_multilingual_v2","eleven_flash_v2_5","eleven_turbo_v2_5")

def validate_speech(speech,language):
    if language!="English":
        raise ValueError("English preview only")
    if speech["model"] not in SPEECH_MODELS or not re.fullmatch(r"[A-Za-z0-9]{10,64}",speech["voice"]):
        raise ValueError("Supported ElevenLabs speech model and voice ID required")
    if not re.fullmatch(r"[!-~]{8,1024}",speech["key"]) or speech["endpoint"]:
        raise ValueError("Fixed-origin speech account required")
    return {"speech_key":speech["key"],"speech_model":speech["model"],"speech_voice":speech["voice"]}

def validate_pair(claude,speech,language):
    result=validate_speech(speech,language)
    if not re.fullmatch(r"claude-[A-Za-z0-9_.-]{1,113}",claude["model"]):
        raise ValueError("Claude model identifier required")
    if not re.fullmatch(r"[!-~]{8,1024}",claude["key"]) or claude["endpoint"]:
        raise ValueError("Fixed-origin account required")
    return {**result,"claude_key":claude["key"],"claude_model":claude["model"]}
