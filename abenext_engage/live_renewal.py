"""Bounded, explicit same-route owner renewal; never changes a license or starts a call."""
import datetime as dt
import hmac
import json
import frappe
from abenext_engage.live_local_authority import MODE,SITE,authorize,scope
from abenext_engage.provider_credentials import private_dir,read_cipher,store_cipher
from abenext_engage.live_admission import stopped

MINUTES=90
FLAG="abenext_engage_live_ui_renewal"

def enabled():
    value=frappe.conf.get(FLAG)
    return str(frappe.local.site)==SITE and frappe.conf.get("abenext_engage_live_authority")==MODE and type(value) is int and value==1

def expiry(value):
    if not isinstance(value,str) or len(value)>40:
        raise ValueError("Invalid authorization expiry")
    end=dt.datetime.fromisoformat(value)
    if end.tzinfo is None or end.utcoffset()!=dt.timedelta(0):
        raise ValueError("UTC expiry required")
    return end

def effective_until(acceptance=None):
    """The opt-in renewal file supersedes the legacy expiry, never silently falls back on corruption."""
    old=frappe.conf.get("abenext_engage_live_local_until")
    if not enabled():
        return old
    from frappe.utils.password import decrypt
    try:
        data=json.loads(decrypt(read_cipher(private_dir()/"engage-live-renewal.enc")))
    except FileNotFoundError:
        return old
    expected=acceptance or frappe.conf.get("abenext_engage_live_owner_acceptance")
    if not isinstance(data,dict) or set(data)!={"acceptance","until"} or not isinstance(expected,str) or not isinstance(data["acceptance"],str) or not hmac.compare_digest(data["acceptance"],expected):
        raise PermissionError("Renewal does not match the accepted route")
    expiry(data["until"])
    return data["until"]

def renewal_until(old,now):
    if now.tzinfo is None or now.utcoffset()!=dt.timedelta(0):
        raise ValueError("UTC clock required")
    if old and expiry(old)>now:
        raise PermissionError("Current authorization is still active")
    return (now+dt.timedelta(minutes=MINUTES)).isoformat()

def review(agent):
    from abenext_engage.live_route_source import snapshot,flag
    from abenext_engage.live_call_ledger import Ledger
    from abenext_engage.live_runtime_api import local_health
    from abenext_engage.live_artifact_crypto import load_key
    if not enabled():raise PermissionError("One-time owner setup required")
    if stopped(private_dir()):raise PermissionError("Persistent stop request requires operator review")
    site,route,acceptance=snapshot()
    if route["agent"]!=agent or frappe.conf.get("abenext_engage_live_owner_acceptance")!=acceptance:
        raise PermissionError("Saved route changed; new owner acceptance required")
    options=scope(site,route["settings"])
    if not flag("abenext_engage_live_runtime_enabled") or not flag("abenext_engage_live_local_urdu_consent_confirmed" if route.get("consent_audio") else "abenext_engage_live_local_english_consent_confirmed"):
        raise PermissionError("Owner runtime and consent acceptance required")
    load_key(private_dir())
    if Ledger(private_dir()).active_calls():
        raise PermissionError("Active or uncertain call requires reconciliation")
    from abenext_engage.execution_api import DT,LIVE_MODE
    if frappe.db.exists("DocType",DT) and frappe.db.exists(DT,{"mode":LIVE_MODE,"state":["in",["Scheduled","Retry scheduled","Awaiting outcome"]]}):
        raise PermissionError("Existing callback jobs require review before renewal")
    health=local_health()
    if not (health["service_reachable"] and health["version_match"] and health["mode"]=="production"):
        raise PermissionError("Install or start the matching standby media service first")
    return site,route,acceptance,options,effective_until(acceptance)

def renew(agent,acceptance,expected_until):
    from abenext_engage.e1_policy import attempt_lock
    from frappe.utils.password import encrypt
    with attempt_lock(private_dir()):
        site,route,current,options,old=review(agent)
        if not isinstance(acceptance,str) or not hmac.compare_digest(acceptance,current) or (expected_until or "")!=(old or ""):
            raise PermissionError("Authorization changed; refresh and review again")
        now=dt.datetime.now(dt.timezone.utc)
        end=renewal_until(old,now)
        authorize(site,options,current,current,end,now=now)
        if stopped(private_dir()):raise PermissionError("Operator stop requested")
        store_cipher(private_dir()/"engage-live-renewal.enc",encrypt(json.dumps({"acceptance":current,"until":end},separators=(",",":"))))
        if effective_until(current)!=end:raise RuntimeError("Renewal read-back failed")
        return end
