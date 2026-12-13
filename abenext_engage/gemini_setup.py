"""Opt-in browser setup, separate from OpenAI and telephone runtime."""
import frappe
from abenext_engage.gemini_policy import validate_key,model_read,SAVE_CONFIRM,VERIFY_CONFIRM,MODELS
from abenext_engage.provider_credentials import private_dir,read_cipher,store_cipher
from abenext_engage.install_setup import status as encryption_status
from abenext_engage.e1_policy import attempt_lock

def enabled():
    flag=frappe.conf.get("abenext_engage_gemini_setup")
    return frappe.session.user=="Administrator" and "abenext_engage" in frappe.get_installed_apps() and type(flag) is int and flag==1

def gate():
    from abenext_engage.ai_api import require_schema
    require_schema()
    if not enabled():
        frappe.throw("Gemini account configuration is not authorized",frappe.PermissionError)

def path():
    return private_dir()/"engage-gemini-account.enc"

def load():
    from frappe.utils.password import decrypt
    return validate_key(decrypt(read_cipher(path())))

def credential_status():
    if not enabled():
        return {"configured":False,"state":"Administrator site authorization required"}
    if not encryption_status()["encryption_key_format_valid"]:
        return {"configured":False,"state":"Secure installation setup required"}
    try:
        load()
        from abenext_engage.ai_api import public_preference,DT
        from abenext_engage.ai_verification import summary
        settings=public_preference(frappe.get_single(DT))
        return {"configured":True,"state":"API key stored securely; model access not yet verified",**summary(path(),settings,"Model access")}
    except FileNotFoundError:
        return {"configured":False,"state":"API key not configured"}
    except Exception:
        return {"configured":False,"unavailable":True,"state":"Saved key could not be read"}

def protected_post():
    request=getattr(frappe.local,"request",None)
    return bool(request and request.method=="POST" and not request.query_string and request.mimetype=="application/json" and
                (request.is_secure or request.headers.get("X-Forwarded-Proto")=="https"))

@frappe.whitelist(methods=["POST"])
def configure(api_key,confirmation=None):
    gate()
    if not protected_post() or confirmation!=SAVE_CONFIRM or not encryption_status()["encryption_key_format_valid"]:
        return {"saved":False,"reason":"Protected HTTPS setup and authorization required"}
    from frappe.utils.password import encrypt
    try:
        key=validate_key(api_key)
    except ValueError:
        return {"saved":False,"reason":"Invalid Gemini API key format. Copy the complete key including AQ. prefix if present."}
    try:
        with attempt_lock(private_dir()):
            store_cipher(path(),encrypt(key))
            if load()!=key:
                return {"saved":False,"reason":"Encrypted key read-back not confirmed"}
        return {"saved":True,"configured":True}
    except Exception:
        return {"saved":False,"reason":"Encrypted key storage could not be confirmed. Check private directory and site encryption key."}

@frappe.whitelist(methods=["POST"])
def verify(confirmation=None):
    gate()
    if confirmation!=VERIFY_CONFIRM:
        return {"verified":False,"state":"Unverified","reason":"Explicit model-read authorization required"}
    from abenext_engage.ai_api import public_preference,DT
    try:
        settings=public_preference(frappe.get_single(DT))
        if settings["ai_provider"]!="Google Gemini" or settings["realtime_model"] not in MODELS:
            return {"verified":False,"state":"Unverified","reason":"Save a Gemini model selection first"}
        with attempt_lock(private_dir()):
            from abenext_engage.ai_verification import record
            from abenext_engage.engage_license_api import licensed_verification
            result=licensed_verification("gemini-model",{"model":settings["realtime_model"]},lambda:model_read(load(),settings["realtime_model"]),lambda r:r.get("verified") is True)
            return record(path(),settings,result)
    except Exception:
        return {"verified":False,"state":"Unverified","reason":"Protected key or model access unavailable"}

@frappe.whitelist(methods=["POST"])
def clear(confirmation=None):
    gate()
    if confirmation!="REMOVE_GEMINI_KEY":
        frappe.throw("Explicit removal authorization required")
    with attempt_lock(private_dir()):
        try:
            read_cipher(path())
            path().unlink()
        except FileNotFoundError:
            pass
    return {"configured":False}
