"""Allowlisted E1-compatible AI configuration, independent of commercial entitlement."""
import re

MODELS = ["gpt-realtime","gpt-realtime-2.1","gpt-realtime-2.1-mini"]
VOICES = ["marin","cedar","alloy","coral","sage","verse"]
FIELDS = ("ai_provider", "realtime_model", "voice")
DEFAULTS = {"ai_provider":"OpenAI","realtime_model":"gpt-realtime","voice":"marin"}
CONFIRM = "AUTHORIZED_AI_SESSION_TEST"


def validate_settings(values):
    if not isinstance(values,dict) or set(values)!=set(FIELDS):
        raise ValueError("Invalid AI settings fields")
    if values["ai_provider"]!="OpenAI" or values["realtime_model"] not in MODELS or values["voice"] not in VOICES:
        raise ValueError("Unsupported AI provider, model or voice")
    return dict(values)


def validate_key(key):
    if not isinstance(key,str) or not re.fullmatch(r"sk-[A-Za-z0-9_-]{17,500}",key):
        raise ValueError("Invalid test API key format")
    return key


def session_update(voice):
    if voice not in VOICES:
        raise ValueError("Unsupported voice")
    return {"type":"session.update","session":{"type":"realtime",
            "instructions":"Configuration test only. Do not generate responses.",
            "output_modalities":["audio"],"max_output_tokens":256,
            "tools":[],"audio":{"input":{"format":{"type":"audio/pcmu"},"turn_detection":None},
            "output":{"format":{"type":"audio/pcmu"},"voice":voice}}}}


def matches_session(event, model, voice):
    if not isinstance(event,dict) or event.get("type")!="session.updated":
        return False
    session=event.get("session")
    if not isinstance(session,dict) or session.get("type")!="realtime":
        return False
    audio=session.get("audio")
    if not isinstance(audio,dict):
        return False
    inp,out=audio.get("input"),audio.get("output")
    if not isinstance(inp,dict) or not isinstance(out,dict):
        return False
    return (session.get("model")==model and out.get("voice")==voice
            and inp.get("format")=={"type":"audio/pcmu"}
            and out.get("format")=={"type":"audio/pcmu"}
            and "turn_detection" in inp and inp["turn_detection"] is None)
