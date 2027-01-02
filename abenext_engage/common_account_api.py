"""Common encrypted draft account storage. No provider requests or dial actions."""
import json
import frappe
from abenext_engage.provider_api import require_admin,DT
from abenext_engage.provider_credentials import private_dir,read_cipher,store_cipher
from abenext_engage.agent_policy import valid_id
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.install_setup import status as encryption_status
from abenext_engage.gemini_setup import protected_post
from abenext_engage.common_account_policy import identity,validate
from abenext_engage.twilio_setup_api import enabled
from abenext_engage.voice_connection_verify import supported,verify_read,PROVIDERS
from abenext_engage.sip_tls import approved_target, probe

def gate():
    require_admin()
    if not enabled() or not encryption_status()["encryption_key_format_valid"]:
        frappe.throw("Secure account setup not authorized or encryption unavailable",frappe.PermissionError)

def path_for(name):
    if not valid_id(name):
        raise ValueError("Invalid connection ID")
    return private_dir()/("engage-common-account-"+name+".enc")

def row_for(name):
    path_for(name)
    row=frappe.db.get_value(DT,name,["voice_provider","connection_type","custom_provider","sip_host","sip_port","sip_transport","api_base_url","status","modified"],as_dict=True)
    if not row or row["status"]!="Draft":
        raise ValueError("Saved connection draft required")
    return row

def load(name):
    from frappe.utils.password import decrypt
    return json.loads(decrypt(read_cipher(path_for(name))))

@frappe.whitelist(methods=["GET"])
def capability():
    require_admin()
    return {"enabled":enabled(),**encryption_status(),"remote_providers":list(PROVIDERS),"live_calls_enabled":False}

def tls_target(name,current):
    # Operator allowlist only; no arbitrary address, DNS lookup, or private-network probing.
    if frappe.local.site.lower().rstrip(".")=="abenext.com" or set(frappe.get_installed_apps())!={"frappe","abenext_engage"}:
        return None
    flag=frappe.conf.get("abenext_engage_sip_tls_test")
    if type(flag) is not int or flag!=1:
        return None
    try:
        return approved_target(name,current,frappe.conf.get("abenext_engage_sip_tls_targets"))
    except (ValueError,TypeError):
        return None

@frappe.whitelist(methods=["GET"])
def status(name):
    gate()
    try:
        row=row_for(name)
        data=load(name)
        same=data["identity"]==identity(row)
        values=validate(data["values"])
        from abenext_engage.ai_verification import summary as receipt
        verified=same and receipt(path_for(name),data["identity"],"Account access")["verified"]
        return {"configured":same,"verified":verified,"account":values["account"],"number":values["number"],"auth":values["auth"],"has_secret":bool(values["secret"]),"has_extra":bool(values["extra"]),"stored":True,"can_verify":same and (supported(data["identity"]) or tls_target(name,data["identity"]) is not None),"state":("Account saved and verified" if verified else "Account saved") if same else "Stored credentials belong to previous connection settings; remove or replace","live_calls_enabled":False}
    except FileNotFoundError:
        return {"configured":False,"stored":False,"state":"Credentials not configured","live_calls_enabled":False}
    except Exception:
        return {"configured":False,"stored":True,"state":"Saved configuration unavailable or incompatible; remove or replace","live_calls_enabled":False}

@frappe.whitelist(methods=["POST"])
def configure(name,expected_modified,profile,confirmation=None):
    gate()
    if not protected_post() or confirmation!="AUTHORIZE_COMMON_ACCOUNT_STORAGE":
        return {"saved":False,"reason":"Protected HTTPS authorization required"}
    try:
        if isinstance(profile,dict) and profile.get("auth")=="credential" and profile.get("secret")=="":
            # Changing only the account ID or number keeps the saved secret of the same connection.
            try:old=load(name)
            except Exception:old=None
            if old and old["identity"]==identity(row_for(name)):
                profile={**profile,"secret":old["values"]["secret"],"extra":profile.get("extra") or old["values"]["extra"]}
        values=validate(profile)
        from frappe.utils.password import encrypt
        with attempt_lock(private_dir()):
            row=row_for(name)
            if str(row["modified"])!=str(expected_modified):
                return {"saved":False,"reason":"Connection changed; reopen before saving credentials"}
            data={"identity":identity(row),"values":values}
            cipher=encrypt(json.dumps(data,separators=(",",":"),ensure_ascii=False))
            if len(cipher)>4096:
                return {"saved":False,"reason":"Encrypted credential size exceeds limit"}
            store_cipher(path_for(name),cipher)
            if load(name)!=data:
                return {"saved":False,"reason":"Credential read-back not confirmed"}
        return {"saved":True,"configured":True,"stored":True,"state":"Account saved","live_calls_enabled":False}
    except Exception:
        return {"saved":False,"reason":"Credential storage not confirmed; check fields and saved connection"}

@frappe.whitelist(methods=["POST"])
def clear(name,confirmation=None):
    gate()
    if not protected_post() or confirmation!="REMOVE_COMMON_ACCOUNT_STORAGE":
        frappe.throw("Protected removal authorization required",frappe.PermissionError)
    with attempt_lock(private_dir()):
        row_for(name)
        path=path_for(name)
        try:
            read_cipher(path)
            path.unlink()
        except FileNotFoundError:
            pass
    return {"configured":False,"stored":False,"state":"Credentials removed","live_calls_enabled":False}

@frappe.whitelist(methods=["POST"])
def verify(name,confirmation=None):
    gate()
    if not protected_post() or confirmation!="AUTHORIZE_COMMON_PROVIDER_READ":
        frappe.throw("Protected read authorization required",frappe.PermissionError)
    try:
        with attempt_lock(private_dir()):
            row=row_for(name)
            data=load(name)
            current=identity(row)
            if current!=data["identity"]:
                return {"verified":False,"reason":"Connection settings changed; replace credentials","live_calls_enabled":False}
            values=validate(data["values"])
            target=tls_target(name,current)
            result=probe(target) if target is not None else verify_read(current,values)
            # A concurrent metadata edit must not yield a success for a stale connection.
            if identity(row_for(name))!=current:
                return {"verified":False,"reason":"Connection changed during verification","live_calls_enabled":False}
            from abenext_engage.ai_verification import record
            if result.get("verified") is True:record(path_for(name),current,result)
            return {**result,"live_calls_enabled":False}
    except Exception:
        return {"verified":False,"reason":"Provider verification could not be confirmed","live_calls_enabled":False}
