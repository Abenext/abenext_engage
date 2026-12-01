"""Separate opt-in Administrator account setup. No call or media runtime access."""
import json
import frappe
from abenext_engage.provider_api import require_admin
from abenext_engage.provider_credentials import private_dir,check_provider,read_cipher,store_cipher
from abenext_engage.provider_test_policy import account_read,CONFIRM as READ_CONFIRM
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.agent_policy import valid_id
from abenext_engage.twilio_setup_policy import permitted,validate,masked,CONFIRM

def enabled():
    return permitted(frappe.get_installed_apps(),frappe.session.user,frappe.conf.get("abenext_engage_twilio_setup"))

def gate():
    require_admin()
    if not enabled():
        frappe.throw("Twilio account setup has not been authorized on this site",frappe.PermissionError)

def path_for(name):
    if not valid_id(name):
        raise ValueError("Invalid provider ID")
    return private_dir()/("engage-twilio-account-"+name+".enc")

def load(name):
    from frappe.utils.password import decrypt
    data=json.loads(decrypt(read_cipher(path_for(name))))
    return validate(data["sid"],data["token"],data["calling_number"])

def summary(data):
    return {"configured":True,"account_sid":masked(data["sid"]),"auth_token":"Stored",
            "calling_number":masked(data["calling_number"]),"live_calls_enabled":False}

@frappe.whitelist(methods=["GET"])
def capability():
    require_admin()
    return {"enabled":enabled(),"live_calls_enabled":False}

@frappe.whitelist(methods=["GET"])
def status(name):
    gate()
    check_provider(name)
    try:
        return summary(load(name))
    except FileNotFoundError:
        return {"configured":False,"live_calls_enabled":False}
    except Exception:
        return {"configured":False,"unavailable":True,"live_calls_enabled":False}

@frappe.whitelist(methods=["POST"])
def configure(name,account_sid,auth_token,calling_number,confirmation=None):
    gate()
    check_provider(name)
    # Do not allow URL/query-string secret submission. Framework CSRF remains mandatory.
    request=frappe.local.request
    if not request or request.method!="POST" or request.query_string or request.mimetype!="application/json":
        frappe.throw("Use the protected configuration form")
    if not request.is_secure and request.headers.get("X-Forwarded-Proto")!="https":
        frappe.throw("HTTPS required")
    if confirmation!=CONFIRM or not frappe.conf.get("encryption_key"):
        frappe.throw("Authorization and existing site encryption key required")
    from frappe.utils.password import encrypt
    try:
        data=validate(account_sid,auth_token,calling_number)
        with attempt_lock(private_dir()):
            check_provider(name)
            store_cipher(path_for(name),encrypt(json.dumps(data,separators=(",",":"))))
        return summary(data)
    except Exception:
        # Never return exception text containing request data.
        return {"configured":False,"unavailable":True,"live_calls_enabled":False}

@frappe.whitelist(methods=["POST"])
def verify(name,confirmation=None):
    gate()
    check_provider(name)
    if confirmation!=READ_CONFIRM:
        frappe.throw("Explicit account verification authorization required")
    try:
        with attempt_lock(private_dir()):
            data=load(name)
            return {**account_read(data["sid"],data["token"]),"live_calls_enabled":False}
    except Exception:
        return {"state":"Unverified","reason":"Account verification unavailable","live_calls_enabled":False}

@frappe.whitelist(methods=["POST"])
def clear(name,confirmation=None):
    gate()
    if confirmation!="REMOVE_TWILIO_ACCOUNT_CONFIGURATION":
        frappe.throw("Explicit credential removal confirmation required")
    with attempt_lock(private_dir()):
        path=path_for(name)
        try:
            read_cipher(path)
            path.unlink()
        except FileNotFoundError:
            pass
    return {"configured":False,"live_calls_enabled":False}
