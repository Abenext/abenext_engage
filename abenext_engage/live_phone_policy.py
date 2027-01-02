"""Production configuration draft. Not an entitlement or dispatch authorization."""
import datetime as dt
import re
from abenext_engage.agent_policy import valid_id

MAX_PROVIDER_SECONDS=86400
# Transport/storage representation bounds, not commercial plan limits.
MAX_SAFE_INTEGER=(1<<53)-1
MAX_POLICY_CIPHER_BYTES=4096


def field_limits():
    # Leave a day of headroom for the current UTC time of day when computing
    # retention expiry. Daily limits must round-trip exactly through JSON/JS.
    retention_max=(dt.date.max-dt.datetime.now(dt.timezone.utc).date()).days-1
    return {"max_seconds":{"min":30,"max":MAX_PROVIDER_SECONDS},
            "daily_calls":{"min":1,"max":MAX_SAFE_INTEGER},
            "retention_days":{"min":1,"max":retention_max}}

def longest_call(central):
    """Signed (commercial) calls use one Gemini connection, which lasts about ten minutes."""
    from abenext_engage.gemini_telephone_session import MAX_CALL_SECONDS
    return MAX_CALL_SECONDS if central else MAX_PROVIDER_SECONDS

FLAGS=("incoming","outgoing","automatic_greeting","recording","transcript","automatic_summary")
LEGACY_FIELDS=set(FLAGS)|{"max_seconds","daily_calls","retention_days","allowed_numbers"}
FIELDS=LEGACY_FIELDS|{"incoming_mode","outgoing_mode","blocked_numbers"}

def valid_number(value):
    return isinstance(value,str) and re.fullmatch(r"\+[1-9][0-9]{7,14}",value) is not None

def master_contact_number(row):
    """Select only an active contact's current international mobile; never infer by name."""
    if not row or row.get("status")!="Active" or not valid_number(row.get("mobile_number")):
        raise ValueError("Select an active contact with a valid international mobile in Contacts")
    return row["mobile_number"]

def number_list(values):
    # Each valid E.164 value occupies at least nine characters. The encrypted
    # policy itself is checked against its existing protected-file size bound.
    if not isinstance(values,list) or len(values)>MAX_POLICY_CIPHER_BYTES//9 or any(not valid_number(n) for n in values) or len(set(values))!=len(values):
        raise ValueError("Use distinct E.164 numbers within the policy storage capacity")
    return sorted(values)

def validate(values):
    if not isinstance(values,dict) or set(values) not in (FIELDS,LEGACY_FIELDS):
        raise ValueError("Complete live configuration required")
    if set(values)==LEGACY_FIELDS:
        values={**values,"incoming_mode":"approved","outgoing_mode":"approved","blocked_numbers":[]}
    out={}
    for flag in FLAGS:
        if type(values[flag]) is not bool:
            raise ValueError("Boolean options required")
        out[flag]=values[flag]
    for field,bounds in field_limits().items():
        lo,hi=bounds["min"],bounds["max"]
        n=values[field]
        if type(n) is not int or not lo<=n<=hi:
            raise ValueError(f"{field} must be a whole number from {lo} to {hi}")
        out[field]=n
    numbers=number_list(values["allowed_numbers"])
    blocked=number_list(values["blocked_numbers"])
    for k,choices in (("incoming_mode",("all","approved")),("outgoing_mode",("manual","approved"))):
        if values[k] not in choices:
            raise ValueError("Invalid number policy")
        out[k]=values[k]
    if any(out[k] and out[k+"_mode"]=="approved" for k in ("incoming","outgoing")) and not set(numbers)-set(blocked):
        raise ValueError("At least one unblocked approved number required")
    out["blocked_numbers"]=blocked
    if out["automatic_summary"] and not out["transcript"]:
        raise ValueError("Automatic summary requires transcript retention")
    out["allowed_numbers"]=sorted(numbers)
    return out

def same_draft(existing,agent,fingerprint,settings):
    """An unchanged save must not revoke an existing exact-route approval."""
    return bool(existing and existing["agent"]==agent and existing["route"]==fingerprint
                and validate(existing["settings"])==validate(settings))

def permits(settings,direction,number):
    options=validate(settings)
    return (direction in ("incoming","outgoing") and options[direction] is True
            and valid_number(number) and number not in options["blocked_numbers"]
            and (options[direction+"_mode"]!="approved" or number in options["allowed_numbers"]))

def defaults():
    return {**dict.fromkeys(FLAGS,False),"max_seconds":60,"daily_calls":3,"retention_days":1,"allowed_numbers":[],"incoming_mode":"all","outgoing_mode":"manual","blocked_numbers":[]}

def validate_route(agent,connection,provider,ai_provider):
    if not valid_id(agent) or not valid_id(connection) or provider!="Twilio" or ai_provider!="Google Gemini":
        raise ValueError("Saved Twilio / Gemini route required")

def readiness(route_ok,runtime_ok,draft_ok,route_matches):
    # These are hard blockers until implemented and independently accepted.
    checks={"saved_route":bool(route_ok),"private_runtime":bool(runtime_ok),
            "configuration_saved":bool(draft_ok),"configuration_matches_route":bool(route_matches),
            "production_media_service":False,"signed_webhook_and_consent_acceptance":False,
            "durable_call_budget_and_idempotency":False,"artifact_access_and_expiry":False,
            "approved_engage_entitlement":False}
    return {"checks":checks,"live_enabled":False,"dispatch_available":False}
