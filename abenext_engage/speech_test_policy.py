"""Bounds and consent for one isolated speech test; no provider calls here."""
from abenext_engage.voice_preview_policy import session_event, validate_language

PORT=8766
MAX_TURNS=3
MAX_INPUT=8*48000
MIN_INPUT=12000
MAX_OUTPUT=15*48000
SESSION_SECONDS=90
CONFIRM="AUTHORIZED_ISOLATED_SPEECH_TEST"


def configuration(settings, language):
    language=validate_language(language)
    event=session_event(settings)
    event["session"]["instructions"]=(
        "Internal fictional voice test. Reply briefly in "+language+
        ". Remember fictional test details within this conversation. No tools or personal data. "
        "Do not request real names, contact details, or financial information.")
    return event


def valid_chunk(data, accumulated, limit):
    if not isinstance(data,bytes) or not 0<len(data)<=16384 or len(data)%2 or accumulated+len(data)>limit:
        raise ValueError("Audio chunk exceeds test bounds")
    return accumulated+len(data)
