"""Non-secret AI profile references for offline agent drafts."""
import frappe
from abenext_engage.ai_provider_policy import PROVIDERS, PENDING

def configured():
    from abenext_engage.ai_api import require_schema, public_preference, DT
    from abenext_engage import ai_profile_api, gemini_setup
    require_schema()
    rows=[]
    for provider, profile in ai_profile_api.all_status().items():
        if profile.get("configured"):
            rows.append({"provider":provider,"model":profile["model"],"voice":profile["voice"],
                         "state":profile["state"],"verified":profile.get("verified",False)})
    settings=public_preference(frappe.get_single(DT))
    if settings["ai_provider"]=="Google Gemini" and settings["realtime_model"]!=PENDING and settings["voice"]!=PENDING:
        profile=gemini_setup.credential_status()
        if profile.get("configured"):
            rows.append({"provider":"Google Gemini","model":settings["realtime_model"],"voice":settings["voice"],
                         "state":profile["state"],"verified":profile.get("verified",False)})
    return sorted(rows,key=lambda row:row["provider"])

def resolve(provider):
    if provider in (None,""):
        return {"ai_provider":"","ai_model":"","ai_voice":""}
    if not isinstance(provider,str) or provider not in PROVIDERS:
        raise ValueError("Invalid AI provider")
    row=next((row for row in configured() if row["provider"]==provider),None)
    if not row:
        raise ValueError("Selected AI configuration unavailable; configure it before saving the agent")
    return {"ai_provider":provider,"ai_model":row["model"],"ai_voice":row["voice"]}
