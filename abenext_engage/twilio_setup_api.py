"""Separate opt-in Administrator account setup. No call or media runtime access."""
import json
import frappe
from abenext_engage.provider_api import require_admin
from abenext_engage.provider_credentials import private_dir,check_provider,read_cipher,store_cipher
from abenext_engage.provider_test_policy import account_read,CONFIRM as READ_CONFIRM
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.agent_policy import valid_id
from abenext_engage.twilio_setup_policy import permitted,validate,CONFIRM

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
    return {"configured":True,"account_sid":data["sid"],"auth_token":"Stored",
            "calling_number":data["calling_number"],"live_calls_enabled":False}

@frappe.whitelist(methods=["GET"])
def capability():
    require_admin()
    from abenext_engage.install_setup import status as encryption_status
    from abenext_engage import __version__
    return {"enabled":enabled(),"api_version":__version__,**encryption_status(),"live_calls_enabled":False}

@frappe.whitelist(methods=["GET"])
def status(name):
    gate()
    check_provider(name)
    try:
        from abenext_engage.ai_verification import summary as receipt
        result=summary(load(name))
        check=receipt(path_for(name),{"check":"twilio"},"Account access")
        return {**result,"verified":check["verified"],"verified_at":check.get("verified_at")}
    except FileNotFoundError:
        return {"configured":False,"live_calls_enabled":False}
    except Exception:
        return {"configured":False,"unavailable":True,"reason":"Stored credentials could not be read or decrypted.","live_calls_enabled":False}

@frappe.whitelist(methods=["POST"])
def configure(name,account_sid,auth_token,calling_number,confirmation=None):
    gate()
    check_provider(name)
    # Do not allow URL/query-string secret submission. Framework CSRF remains mandatory.
    def rejected(reason):
        return {"saved":False,"reason":reason,"live_calls_enabled":False}
    request=getattr(frappe.local,"request",None)
    if not request or request.method!="POST" or request.query_string or request.mimetype!="application/json":
        return rejected("Protected POST JSON request required.")
    if not request.is_secure and request.headers.get("X-Forwarded-Proto")!="https":
        return rejected("HTTPS required. Check trusted reverse proxy configuration.")
    if confirmation!=CONFIRM:
        return rejected("Account configuration authorization required.")
    if not frappe.conf.get("encryption_key"):
        return rejected("Site encryption key is unavailable. Contact the administrator.")
    try:
        if auth_token=="":
            # Changing only the number keeps the saved token of the same account.
            try:old=load(name)
            except Exception:old=None
            if old and old["sid"]==account_sid:auth_token=old["token"]
        data=validate(account_sid,auth_token,calling_number)
    except (ValueError,TypeError):
        return rejected("Invalid Account SID, Auth Token or international calling number format.")
    from frappe.utils.password import encrypt
    try:
        with attempt_lock(private_dir()):
            check_provider(name)
            store_cipher(path_for(name),encrypt(json.dumps(data,separators=(",",":"))))
            if load(name)!=data:
                return rejected("Encrypted storage read-back did not match. Reopen the connection before retrying.")
        return {"saved":True,**summary(data)}
    except Exception:
        # Never return raw exception text, credentials or encrypted values.
        return rejected("Encrypted storage could not be confirmed. Check the site encryption key and private directory permissions.")

def diagnose_saved_accounts():
    """Administrator-only CLI diagnostic; returns no raw credentials or key."""
    gate()
    rows=frappe.get_all("ABX Engage Voice Provider",filters={"voice_provider":"Twilio","connection_type":"Voice API","status":"Draft"},fields=["name","connection_name"],limit_page_length=100)
    output=[]
    for row in rows:
        state=status(row.name)
        output.append({"name":row.name,"connection_name":row.connection_name,
                       "configured":state.get("configured",False),
                       "unavailable":state.get("unavailable",False),
                       "reason":state.get("reason","Encrypted credentials readable" if state.get("configured") else "No saved credential file")})
    return {"encryption_key_present":bool(frappe.conf.get("encryption_key")),"connections":output,"live_calls_enabled":False}

@frappe.whitelist(methods=["POST"])
def verify(name,confirmation=None):
    gate()
    check_provider(name)
    if confirmation!=READ_CONFIRM:
        frappe.throw("Explicit account verification authorization required")
    try:
        with attempt_lock(private_dir()):
            data=load(name)
            from abenext_engage.engage_license_api import licensed_verification
            account=licensed_verification("twilio-account",{"connection":name,"account":data["sid"]},lambda:account_read(data["sid"],data["token"]),lambda r:r.get("state")=="Account access verified")
            if account.get("state")!="Account access verified":
                return {**account,"live_calls_enabled":False}
            from abenext_engage.twilio_number_policy import number_read
            number=licensed_verification("twilio-number",{"connection":name,"account":data["sid"],"number":data["calling_number"]},lambda:number_read(data["sid"],data["token"],data["calling_number"]),lambda r:r.get("verified") is True)
            from abenext_engage.ai_verification import record
            record(path_for(name),{"check":"twilio"},{"verified":True})
            return {**account,"reason":account["reason"]+"; "+number["reason"],"number_verified":number["verified"],"live_calls_enabled":False}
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
