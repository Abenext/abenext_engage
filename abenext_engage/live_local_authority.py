"""Explicit, site-owner authorization for bounded standalone calls.

Not a Central grant, commercial license, fallback, or caller-controlled option.
Only the owner's abenext.com installation is eligible. Exact saved route,
one approved recipient, a short approval window and no retained artifacts.
"""
import datetime as dt
import hmac
import re
from abenext_engage.live_phone_policy import validate,MAX_PROVIDER_SECONDS

SITE = "abenext.com"
MODE = "local-owner"
DIGEST = re.compile(r"[0-9a-f]{64}")

def authority(value):
    if value is None or value == "central":
        return "central"
    if value == MODE:
        return MODE
    raise PermissionError("Unknown production authorization mode")

def scope(site, settings):
    options = validate(settings)
    if (site != SITE or not options["outgoing"] or options["incoming"]
            or options["outgoing_mode"] != "approved"
            or len(options["allowed_numbers"]) != 1
            or options["allowed_numbers"][0] in options["blocked_numbers"]
            or options["max_seconds"] > MAX_PROVIDER_SECONDS
            or any(options[k] for k in ("recording", "transcript", "automatic_summary"))):
        raise PermissionError("Standalone scope requires one approved outgoing number, a saved daily call limit, provider-bounded duration per call, no retained artifacts or incoming calls")
    return options

def authorize(site, settings, acceptance, approved_digest, approved_until, *, now=None):
    scope(site, settings)
    if (not isinstance(acceptance, str) or not DIGEST.fullmatch(acceptance)
            or not isinstance(approved_digest, str)
            or not hmac.compare_digest(acceptance, approved_digest)):
        raise PermissionError("Exact owner approval required")
    now = now or dt.datetime.now(dt.timezone.utc)
    if not isinstance(approved_until, str) or len(approved_until) > 40:
        raise PermissionError("Explicit UTC approval expiry required")
    end = dt.datetime.fromisoformat(approved_until)
    if end.tzinfo is None or end.utcoffset() != dt.timedelta(0) or not now < end <= now + dt.timedelta(hours=2):
        raise PermissionError("Owner approval expired or exceeds two hours")
    return min(end.timestamp(), now.timestamp() + 120)


def expiry(value):
    if not isinstance(value,str) or len(value)>40:
        raise ValueError("Invalid authorization expiry")
    end=dt.datetime.fromisoformat(value)
    if end.tzinfo is None or end.utcoffset()!=dt.timedelta(0):
        raise ValueError("UTC expiry required")
    return end

def renewal_until(old,now):
    if now.tzinfo is None or now.utcoffset()!=dt.timedelta(0):
        raise ValueError("UTC clock required")
    if old and expiry(old)>now:
        raise PermissionError("Current authorization is still active")
    return (now+dt.timedelta(minutes=90)).isoformat()

