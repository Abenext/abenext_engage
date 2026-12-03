"""Production configuration draft. Not an entitlement or dispatch authorization."""
import re
from abenext_engage.agent_policy import valid_id

FLAGS=("incoming","outgoing","automatic_greeting","recording","transcript","automatic_summary")
FIELDS=set(FLAGS)|{"max_seconds","daily_calls","retention_days","allowed_numbers"}

def validate(values):
    if not isinstance(values,dict) or set(values)!=FIELDS:
        raise ValueError("Complete live configuration required")
    out={}
    for flag in FLAGS:
        if type(values[flag]) is not bool:
            raise ValueError("Boolean options required")
        out[flag]=values[flag]
    for field,lo,hi in (("max_seconds",30,90),("daily_calls",1,20),("retention_days",1,7)):
        n=values[field]
        if type(n) is not int or not lo<=n<=hi:
            raise ValueError("Invalid bounded call or retention limit")
        out[field]=n
    numbers=values["allowed_numbers"]
    if not isinstance(numbers,list) or len(numbers)>10 or any(not isinstance(n,str) or not re.fullmatch(r"\+[1-9]\d{7,14}",n) for n in numbers):
        raise ValueError("Use up to ten approved E.164 numbers")
    if len(set(numbers))!=len(numbers):
        raise ValueError("Duplicate approved number")
    if (out["incoming"] or out["outgoing"]) and not numbers:
        raise ValueError("Approved numbers required for requested call directions")
    if out["automatic_summary"] and not out["transcript"]:
        raise ValueError("Automatic summary requires transcript retention")
    out["allowed_numbers"]=sorted(numbers)
    return out

def defaults():
    return {**dict.fromkeys(FLAGS,False),"max_seconds":60,"daily_calls":3,"retention_days":1,"allowed_numbers":[]}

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
