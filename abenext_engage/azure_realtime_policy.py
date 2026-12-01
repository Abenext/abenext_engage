"""Strict Azure OpenAI resource routing for bounded Realtime preview."""
import re
from urllib.parse import urlsplit,urlencode
from abenext_engage.ai_policy import VOICES
from abenext_engage.voice_preview_policy import FORMAT

def connection(endpoint,deployment,voice,key):
    u=urlsplit(endpoint)
    if u.scheme!="https" or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}\.openai\.azure\.com",u.hostname or "") or u.netloc!=u.hostname or u.path not in ("","/") or u.query or u.fragment:
        raise ValueError("Azure resource origin required")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}",deployment) or voice not in VOICES or not re.fullmatch(r"[!-~]{8,1024}",key):
        raise ValueError("Invalid Azure deployment, voice or key")
    return "wss://"+u.hostname+"/openai/v1/realtime?"+urlencode({"model":deployment}),{"api-key":key}

def confirmed_session(event,voice):
    try:
        s=event["session"]
        audio=s["audio"]
        # Azure deployment aliases need not equal the returned underlying model name.
        return (event["type"]=="session.updated" and s["type"]=="realtime"
                and isinstance(s.get("model"),str) and s["model"].startswith("gpt-realtime")
                and audio["input"]["format"]==FORMAT and audio["input"]["turn_detection"] is None
                and audio["output"]["format"]==FORMAT and audio["output"]["voice"]==voice)
    except (KeyError,TypeError):
        return False
