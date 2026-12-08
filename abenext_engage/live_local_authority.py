"""Explicit, site-owner authorization for the first real standalone call.

Not a Central grant, commercial license, fallback, or caller-controlled option.
Only the owner's abenext.com installation is eligible. Exact saved route,
one approved recipient, a short approval window and no retained artifacts.
"""
import datetime as dt
import hmac
import re
from abenext_engage.live_phone_policy import validate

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
            or options["daily_calls"] != 1 or options["max_seconds"] > 60
            or any(options[k] for k in ("recording", "transcript", "automatic_summary"))):
        raise PermissionError("Standalone first-call scope requires one approved outgoing number, one call, up to 60 seconds, no retained artifacts or incoming calls")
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
