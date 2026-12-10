"""Administrator grant configuration and preflight. Production dispatcher remains locked."""
import hashlib
import json
import frappe
from abenext_engage.agent_api import require_admin
from abenext_engage.gemini_setup import protected_post
from abenext_engage.provider_credentials import private_dir,read_cipher,store_cipher
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.live_authorization_policy import approval_digest
from abenext_engage.engage_license_client import origin,decode,credentials,fetch_grant

def config():
    central=origin(frappe.conf.get("abenext_engage_central_origin"))
    public=frappe.conf.get("abenext_engage_central_public_key")
    decode(public,32)
    return central,public

def path():return private_dir()/"engage-central-api.enc"

def load_auth():
    from frappe.utils.password import decrypt
    data=json.loads(decrypt(read_cipher(path())))
    if set(data)!={"origin","public_key_hash","key","secret"}:raise ValueError("Invalid stored credentials")
    central,public=config()
    if data["origin"]!=central or data["public_key_hash"]!=hashlib.sha256(decode(public,32)).hexdigest():
        raise ValueError("Central trust settings changed; reconfigure credentials")
    return credentials(data["key"],data["secret"])

def binding(agent):
    from abenext_engage.live_phone_api import load,route
    from abenext_engage.common_voice_api import selected
    from abenext_engage import twilio_setup_api,gemini_setup
    saved=load()
    fingerprint,_=route(agent)
    if not saved or saved["agent"]!=agent or saved["route"]!=fingerprint:
        raise ValueError("Save current live configuration first")
    doc,_=selected(agent)
    # Hash encrypted credential revisions, never send provider credentials to Central Server.
    revisions=[read_cipher(twilio_setup_api.path_for(doc.get("provider_connection"))),
               read_cipher(gemini_setup.path())]
    route_revision=hashlib.sha256(json.dumps([fingerprint,*revisions],separators=(",",":")).encode()).hexdigest()
    site=str(frappe.local.site)
    digest=approval_digest(site,route_revision,saved["revision"],saved["settings"])
    return site,digest,saved["settings"]

@frappe.whitelist(methods=["GET"])
def status(agent):
    require_admin()
    result={"central_configured":False,"credentials_saved":False,"route_digest":None,"live_enabled":False}
    try:
        central,_=config()
        result.update(central_configured=True,central_origin=central)
        load_auth()
        result["credentials_saved"]=True
    except Exception:pass
    try:
        from abenext_engage.live_route_source import snapshot
        site,route,acceptance=snapshot()
        if route["agent"]!=agent:raise ValueError("Saved route changed")
        result.update(site=site,route_digest=route["digest"],
                      owner_accepted=frappe.conf.get("abenext_engage_live_owner_acceptance")==acceptance)
    except Exception:pass
    return result

@frappe.whitelist(methods=["POST"])
def configure(agent,api_key,api_secret,confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="SAVE_ENGAGE_CENTRAL_CREDENTIALS":
        frappe.throw("Protected licensing setup required",frappe.PermissionError)
    try:
        central,public=config()
        data={**credentials(api_key,api_secret),"origin":central,"public_key_hash":hashlib.sha256(decode(public,32)).hexdigest()}
        from frappe.utils.password import encrypt
        with attempt_lock(private_dir()):
            store_cipher(path(),encrypt(json.dumps(data,separators=(",",":"))))
            if load_auth()!=credentials(api_key,api_secret):raise ValueError("Read-back mismatch")
        return {"saved":True,**status(agent)}
    except Exception:
        return {"saved":False,"reason":"Configure the trusted Central Server origin and public key locally; verify credentials and storage.","live_enabled":False}

@frappe.whitelist(methods=["POST"])
def verify(agent,confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="VERIFY_ENGAGE_GRANT":
        frappe.throw("Protected grant check required",frappe.PermissionError)
    try:
        if type(frappe.conf.get("abenext_engage_grant_check_enabled")) is not int or frappe.conf.get("abenext_engage_grant_check_enabled")!=1:
            raise ValueError("Operator grant-check authorization absent")
        from abenext_engage.live_operator_api import stopped
        from abenext_engage.live_runtime_api import local_health
        from abenext_engage.live_artifact_crypto import load_key
        with attempt_lock(private_dir()):
            from abenext_engage.live_route_source import snapshot
            site,route,acceptance=snapshot()
            if route["agent"]!=agent:raise ValueError("Saved route changed")
            central,public=config()
            grant=fetch_grant(central,public,load_auth(),site,route["digest"],route["settings"])
            if snapshot()!=(site,route,acceptance) or config()!=(central,public):raise ValueError("Route or trust changed")
            health=local_health()
            load_key(private_dir())
            checks={"signed_grant":True,"route_matches":True,"limits_match":True,
                    "media_reachable":health["service_reachable"],"media_version_matches":health["version_match"],
                    "artifact_key":True,"stop_not_requested":not stopped(),
                    "production_route_loader_accepted":frappe.conf.get("abenext_engage_live_owner_acceptance")==acceptance,"provider_acceptance":False}
        return {"verified":True,"expires":grant["expires"],"checks":checks,"live_enabled":False,
                "reason":"Signed grant verified for this saved route. Production acceptance remains locked."}
    except Exception:
        return {"verified":False,"live_enabled":False,"reason":"Grant check not confirmed. Check central authorization, trusted key, credentials and current route approval."}
