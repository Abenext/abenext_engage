"""Proposed production entitlement verification contract, not an approved central API.

Trust anchor and signed grants must come from the approved licensing authority.
No grant issuer, bundled public key, self-approval or network fallback.
"""
import datetime as dt
import json
import re

def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")

def verify_grant(grant,signature,public_key,site,route_digest,*,now=None):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    now=now or dt.datetime.now(dt.timezone.utc)
    if not isinstance(grant,dict) or set(grant)!={"product","site","route_digest","not_before","expires","directions","max_daily_calls","max_seconds","artifacts"}:
        raise ValueError("Exact entitlement grant required")
    Ed25519PublicKey.from_public_bytes(public_key).verify(signature,canonical(grant))
    if grant["product"]!="abenext_engage" or grant["site"]!=site or grant["route_digest"]!=route_digest or not re.fullmatch(r"[0-9a-f]{64}",route_digest):
        raise ValueError("Entitlement identity mismatch")
    start=dt.datetime.fromisoformat(grant["not_before"])
    end=dt.datetime.fromisoformat(grant["expires"])
    if start.tzinfo is None or end.tzinfo is None or not start<=now<end or end-start>dt.timedelta(hours=24):
        raise ValueError("Entitlement expired or invalid lifetime")
    directions=grant["directions"]
    if not isinstance(directions,list) or not directions or any(x not in ("incoming","outgoing") for x in directions) or len(set(directions))!=len(directions):
        raise ValueError("Invalid grant directions")
    for k,lo,hi in (("max_daily_calls",1,20),("max_seconds",30,90)):
        if type(grant[k]) is not int or not lo<=grant[k]<=hi:
            raise ValueError("Invalid grant bounds")
    if type(grant["artifacts"]) is not bool:
        raise ValueError("Invalid artifact entitlement")
    return grant

def check_settings(grant,settings):
    from abenext_engage.live_phone_policy import validate
    options=validate(settings)
    if any(options[k] and k not in grant["directions"] for k in ("incoming","outgoing")):
        raise ValueError("Direction not entitled")
    if options["daily_calls"]>grant["max_daily_calls"] or options["max_seconds"]>grant["max_seconds"]:
        raise ValueError("Requested limits exceed entitlement")
    if any(options[k] for k in ("recording","transcript","automatic_summary")) and grant["artifacts"] is not True:
        raise ValueError("Artifacts not entitled")
    return True

def approval_digest(site,provider_fingerprint,revision,settings):
    """Bind the proposed entitlement to the complete saved configuration.
    This is not itself a grant or a verified provider fingerprint.
    """
    import hashlib
    from abenext_engage.live_runtime_policy import site_name
    from abenext_engage.live_phone_policy import validate
    site_name(site)
    if not isinstance(provider_fingerprint,str) or not re.fullmatch(r"[0-9a-f]{64}",provider_fingerprint):
        raise ValueError("Exact provider route fingerprint required")
    if not isinstance(revision,str) or not re.fullmatch(r"[0-9a-f]{32}",revision):
        raise ValueError("Exact saved revision required")
    return hashlib.sha256(canonical({"product":"abenext_engage","site":site,
        "provider_fingerprint":provider_fingerprint,"revision":revision,"settings":validate(settings)})).hexdigest()
