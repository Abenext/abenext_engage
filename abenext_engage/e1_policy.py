"""Pure policy helpers for the isolated voice proof. No provider or Frappe dependency."""
import datetime as dt
import json
import os
import stat
import fcntl
from contextlib import contextmanager
import re
from pathlib import Path
from urllib.parse import urlsplit

TERMINAL = {"completed", "busy", "failed", "no-answer", "canceled"}


def test_allowed(flag, apps, user):
    return type(flag) is int and flag == 1 and set(apps) == {"frappe", "abenext_engage"} and user == "Administrator"


def evidence_status(evidence):
    if evidence.get("carrier_status") not in TERMINAL:
        return "Uncertain"
    if evidence.get("ai_provider")=="Google Gemini":
        if (evidence.get("carrier_status")=="completed" and not evidence.get("error")
                and all(type(evidence.get(k)) is int and evidence[k]>0 for k in ("input_frames","audio_frames","completed_turns","acknowledged_frames"))
                and evidence.get("relay_completed") is True):
            return "Completed"
        return "Failed"
    if (evidence.get("carrier_status") == "completed" and evidence.get("audio_frames", 0) > 0
            and evidence.get("latency_ms") and not evidence.get("error")):
        return "Completed"
    return "Failed"


def validate_config(c, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    if c.get("mode") != "E1_TEST" or not all(c.get(k) is True for k in ("authorized", "consent_confirmed", "provider_budget_confirmed")):
        raise ValueError("Explicit authorization, consent and provider budget confirmation required")
    expiry = dt.datetime.fromisoformat(c["expires_utc"].replace("Z", "+00:00"))
    if expiry.tzinfo is None or not now < expiry <= now + dt.timedelta(hours=24):
        raise ValueError("Authorization must expire within 24 hours")
    if not all(re.fullmatch(r"\+[1-9]\d{7,14}", c[k]) for k in ("from_number", "to_number")) or c["from_number"] == c["to_number"]:
        raise ValueError("Distinct E.164 test numbers required")
    if not re.fullmatch(r"AC[0-9a-fA-F]{32}", c["account_sid"]) or not isinstance(c.get("auth_token"),str) or len(c["auth_token"]) < 20:
        raise ValueError("Provider credentials missing")
    u = urlsplit(c["public_base"])
    if u.scheme != "https" or not u.hostname or u.path or u.query or u.fragment or u.username or u.password or u.port not in (None, 443):
        raise ValueError("Dedicated HTTPS origin required")
    if type(c["max_seconds"]) is not int or not 30 <= c["max_seconds"] <= 120 or type(c["port"]) is not int or not 1024 <= c["port"] <= 65535:
        raise ValueError("Invalid duration or port")
    provider=c.get("ai_provider","OpenAI")
    from abenext_engage.call_artifacts import recording_policy
    recording, _ = recording_policy(c)
    if provider=="Google Gemini":
        from abenext_engage.gemini_policy import validate_key
        from abenext_engage.gemini_telephone_session import setup, MAX_SECONDS
        if c.get("gemini_telephone_authorized") is not True or c["max_seconds"]>MAX_SECONDS:
            raise ValueError("Explicit Gemini proof authorization and bounded duration required")
        for flag in ("transcript_enabled","transcript_consent_confirmed","automatic_greeting"):
            if type(c.get(flag,False)) is not bool:
                raise ValueError("Invalid artifact or greeting policy")
        if (recording or c.get("transcript_enabled")) and c.get("gemini_artifacts_authorized") is not True:
            raise ValueError("Separate artifact authorization required")
        if c.get("transcript_enabled") and c.get("transcript_consent_confirmed") is not True:
            raise ValueError("Separate transcript consent required")
        validate_key(c.get("gemini_api_key"))
        setup(c["model"],c["voice"],c.get("language","English + Urdu"),c.get("greeting",""),c.get("instructions",""))
    elif provider=="OpenAI":
        if not isinstance(c.get("openai_api_key"),str) or len(c["openai_api_key"])<20:
            raise ValueError("Provider credentials missing")
        if c["model"] not in {"gpt-realtime", "gpt-realtime-2.1", "gpt-realtime-2.1-mini"} or c["voice"] not in {"marin", "cedar", "alloy", "coral", "sage", "verse"}:
            raise ValueError("Unsupported proof model or voice")
    else:
        raise ValueError("Unsupported proof provider")
    return c


def load_config(path):
    p = Path(path)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "r") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077 or st.st_uid != os.getuid() or st.st_size > 65536:
            raise ValueError("Protected config required (0600)")
        return validate_config(json.load(f))


@contextmanager
def attempt_lock(private):
    """One process per test site; never unlink a live lock file."""
    fd = os.open(Path(private) / "engage-e1.lock",
                 os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, "a") as lock:
        st = os.fstat(lock.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
            raise RuntimeError("Unsafe E1 lock")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another E1 operation is active") from None
        yield
