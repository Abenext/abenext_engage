"""Administrator-only encrypted profiles, independent of live runtime."""
import json
import frappe
from abenext_engage.ai_profile_policy import PROFILES,READS,validate,read_account
from abenext_engage.provider_credentials import private_dir,read_cipher,store_cipher
from abenext_engage.install_setup import status as encryption_status
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.gemini_setup import protected_post

def enabled():
    flag=frappe.conf.get("abenext_engage_ai_profiles")
    return frappe.session.user=="Administrator" and "abenext_engage" in frappe.get_installed_apps() and type(flag) is int and flag==1

def gate():
    from abenext_engage.ai_api import require_schema
    require_schema()
    if not enabled() or not encryption_status()["encryption_key_format_valid"]:
        frappe.throw("Secure account setup not authorized or encryption unavailable",frappe.PermissionError)

def path(provider):
    if provider not in PROFILES:
        raise ValueError("Unknown provider profile")
    return private_dir()/("engage-ai-profile-"+PROFILES[provider][0]+".enc")

def load(provider):
    from frappe.utils.password import decrypt
    return validate(provider,json.loads(decrypt(read_cipher(path(provider)))))

def summary(provider):
    base={"enabled":enabled() and encryption_status()["encryption_key_format_valid"],
          "endpoint_needed":PROFILES[provider][1],"key_needed":PROFILES[provider][2],"can_verify":provider in READS,"configured":False}
    if not base["enabled"]:
        return {**base,"state":"Secure account setup requires site authorization and encryption"}
    try:
        data=load(provider)
        from abenext_engage.ai_verification import summary
        return {**base,"configured":True,"key_stored":bool(data["key"]),"endpoint":data["endpoint"],
                "model":data["model"],"voice":data["voice"],"state":"Account configuration stored; access not verified",**summary(path(provider),{"provider":provider},"Account metadata access")}
    except FileNotFoundError:
        return {**base,"state":"Account not configured"}
    except Exception:
        return {**base,"unavailable":True,"state":"Saved profile unavailable; contact administrator"}

def all_status():
    return {name:summary(name) for name in PROFILES}

@frappe.whitelist(methods=["POST"])
def configure(provider,profile,confirmation=None):
    gate()
    if not protected_post() or confirmation!="AUTHORIZE_AI_PROFILE_STORAGE":
        return {"saved":False,"reason":"Protected HTTPS setup and authorization required"}
    try:
        if provider not in PROFILES or not isinstance(profile,dict):
            raise ValueError("Invalid provider profile")
        with attempt_lock(private_dir()):
            try:
                existing=load(provider)
            except FileNotFoundError:
                existing=None
            if profile.get("key")=="" and existing:
                profile={**profile,"key":existing["key"]}
            try:
                data=validate(provider,profile)
            except ValueError:
                return {"saved":False,"reason":"Check required model, endpoint and key fields"}
            from frappe.utils.password import encrypt
            cipher=encrypt(json.dumps(data,separators=(",",":")))
            if len(cipher)>4096:
                return {"saved":False,"reason":"Profile exceeds protected storage limit"}
            store_cipher(path(provider),cipher)
            if load(provider)!=data:
                return {"saved":False,"reason":"Encrypted profile read-back not confirmed"}
        return {"saved":True}
    except Exception:
        return {"saved":False,"reason":"Protected profile storage could not be confirmed"}

@frappe.whitelist(methods=["POST"])
def verify(provider,confirmation=None):
    gate()
    if confirmation!="AUTHORIZE_AI_PROFILE_READ":
        return {"verified":False,"state":"Unverified","reason":"Explicit account-read authorization required"}
    from abenext_engage.ai_api import public_preference,DT
    try:
        if public_preference(frappe.get_single(DT))["ai_provider"]!=provider:
            return {"verified":False,"state":"Unverified","reason":"Save selected provider first"}
        with attempt_lock(private_dir()):
            from abenext_engage.ai_verification import record
            from abenext_engage.engage_license_api import licensed_verification
            result=licensed_verification("ai-profile",{"provider":provider},lambda:read_account(provider,load(provider)["key"]),lambda r:r.get("verified") is True)
            return record(path(provider),{"provider":provider},result)
    except Exception:
        return {"verified":False,"state":"Unverified","reason":"Protected profile or account access unavailable"}

@frappe.whitelist(methods=["POST"])
def clear(provider,confirmation=None):
    gate()
    if confirmation!="REMOVE_AI_PROFILE":
        frappe.throw("Explicit removal authorization required")
    with attempt_lock(private_dir()):
        try:
            read_cipher(path(provider))
            path(provider).unlink()
        except FileNotFoundError:
            pass
    return {"configured":False}
