"""Administrator-only production configuration. No external requests or dispatch."""
import hashlib
import json
import frappe
from abenext_engage.agent_api import require_admin
from abenext_engage.common_voice_api import selected
from abenext_engage.provider_credentials import private_dir,read_cipher,store_cipher,check_provider
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.gemini_setup import protected_post
from abenext_engage.live_phone_policy import longest_call,validate,defaults,validate_route,readiness,same_draft,field_limits,MAX_POLICY_CIPHER_BYTES,master_contact_number

def path():
    return private_dir()/"engage-live-phone-draft.enc"

def route(agent):
    from abenext_engage import twilio_setup_api,gemini_setup
    from abenext_engage.twilio_setup_policy import masked
    doc,settings=selected(agent)
    connection=doc.get("provider_connection")
    check_provider(connection)
    validate_route(agent,connection,"Twilio",settings["ai_provider"])
    twilio_setup_api.gate()
    gemini_setup.gate()
    carrier=twilio_setup_api.load(connection)
    gemini_setup.load()
    snapshot={"agent":agent,"connection":connection,"modified":str(doc.modified),
              "model":settings["ai_model"],"voice":settings["ai_voice"],"language":doc.language,
              "account_sid":carrier["sid"],"calling_number":carrier["calling_number"]}
    fingerprint=hashlib.sha256(json.dumps(snapshot,sort_keys=True).encode()).hexdigest()
    return fingerprint,{"provider":"Twilio","ai_provider":"Google Gemini","number":masked(carrier["calling_number"]),
                        "model":snapshot["model"],"voice":snapshot["voice"],"language":snapshot["language"]}

def load():
    from frappe.utils.password import decrypt
    try:
        data=json.loads(decrypt(read_cipher(path())))
    except FileNotFoundError:
        return None
    if not isinstance(data,dict) or set(data)!={"agent","route","settings","revision"}:
        raise ValueError("Invalid saved configuration")
    data["settings"]=validate(data["settings"])
    return data

def local_contact_mode():
    return frappe.conf.get("abenext_engage_live_authority")=="local-owner" and str(frappe.local.site)=="abenext.com"

def contact_candidates():
    if not local_contact_mode() or not frappe.db.exists("DocType","ABX Engage Contact"):
        return []
    rows=frappe.get_all("ABX Engage Contact",filters={"status":"Active"},
        fields=["name","contact_name","mobile_number","status","reference"],order_by="modified desc, name asc",limit_page_length=100)
    result=[]
    for row in rows:
        try:
            from abenext_engage.e2_api import resolved_contact
            number=master_contact_number(resolved_contact(row))
            result.append({"name":row.name,"label":row.contact_name,"number":number})
        except ValueError:pass
    return result

def report(agent):
    from abenext_engage.install_setup import runtime_health
    try:
        fingerprint,public=route(agent)
    except Exception:
        fingerprint,public=None,None
    try:
        saved=load()
    except Exception:
        return {"available":False,"live_enabled":False,"reason":"Saved configuration unreadable. Operator recovery required."}
    match=bool(saved and fingerprint and saved["agent"]==agent and saved["route"]==fingerprint)
    same=bool(saved and saved["agent"]==agent)
    state=readiness(public is not None,runtime_health()["ready"],saved is not None,match)
    from abenext_engage.live_runtime_api import local_health
    health=local_health()
    state["checks"]["locked_media_service_reachable"]=health["service_reachable"]
    state["checks"]["media_service_version_matches"]=health["version_match"]
    state["media_health"]=health
    state["activation"]={"available":False,"reason":"Current signed grant, exact route approval and production runtime required."}
    from abenext_engage.live_operator_api import stopped,runtime_state
    runtime=runtime_state()
    active=match and health.get("live_enabled") is True and runtime.get("live_enabled") is True and runtime.get("agent")==agent and runtime.get("revision")==(saved["revision"] if saved else None)
    state["live_enabled"]=active
    state["dispatch_available"]=active and runtime.get("dispatch_available") is True
    state["checks"]["production_media_service"]=active
    local_active=active and runtime.get("authorization_mode")=="local-owner"
    state["authorization_mode"]=runtime.get("authorization_mode") if active else None
    state["checks"]["standalone_owner_authorization"]=local_active
    if active:
        state["activation"]={"available":True,"reason":"Authorized standalone owner runtime connected." if local_active else "Authorized production runtime connected."}
        state["checks"]["approved_engage_entitlement"]=not local_active
    from abenext_engage.live_artifact_crypto import load_key
    try:
        load_key(private_dir());key_ready=True
    except Exception:
        key_ready=False
    state["checks"]["artifact_encryption_key_ready"]=key_ready
    state["stop_requested"]=stopped()
    from abenext_engage.gemini_telephone_session import MAX_LOCAL_SECONDS
    extended=bool(same and saved["settings"]["max_seconds"]>MAX_LOCAL_SECONDS)
    if extended and not active:
        state["activation"]["reason"]="Extended calls require approved provider-retention disclosure, exact owner authorization and provider-supported duration."
    return {"available":True,"route":public,"settings":saved["settings"] if same else {**defaults(),"max_seconds":300,"daily_calls":20},
            "field_limits":{**field_limits(),"max_seconds":{"min":30,"max":longest_call(central_calls())}},
            "contact_master_mode":local_contact_mode(),"contact_candidates":contact_candidates(),
            "revision":saved["revision"] if saved else "",
            "other_agent":bool(saved and not same),
            "reason":"Authorized production service connected. Calls require consent and current route approval." if active else ("Extended duration draft saved; separate long-session disclosure and owner authorization required." if extended else "Settings are kept on this site. Turn calling on in step 3."),
            **state}

def central_calls():
    from abenext_engage import live_local_authority as local
    return local.authority(frappe.conf.get("abenext_engage_live_authority"))!=local.MODE

@frappe.whitelist(methods=["GET"])
def status(agent):
    require_admin()
    return report(agent)

def stale(agent):
    """True when the agent, its voice or its Twilio account changed after the call settings were saved."""
    saved=load()
    return bool(saved and saved["agent"]==agent and saved["route"]!=route(agent)[0])

def refit(agent):
    """Keep the owner's own call settings for the changed agent. Calling stays off until it is turned on again."""
    from frappe.utils.password import encrypt
    import secrets
    with attempt_lock(private_dir()):
        saved=load()
        if not saved or saved["agent"]!=agent:raise ValueError("Saved call settings required")
        fingerprint,_=route(agent)
        if saved["route"]==fingerprint:return False
        item={**saved,"route":fingerprint,"revision":secrets.token_hex(16)}
        store_cipher(path(),encrypt(json.dumps(item,separators=(",",":"))))
        if load()!=item:raise ValueError("Configuration read-back failed")
        return True

@frappe.whitelist(methods=["POST"])
def save(agent,settings,revision="",confirmation=None,approved_contact=None):
    require_admin()
    if not protected_post() or confirmation!="SAVE_LIVE_CONFIGURATION_DRAFT":
        frappe.throw("Protected configuration authorization required",frappe.PermissionError)
    try:
        values=validate(json.loads(settings) if isinstance(settings,str) else settings)
        most=longest_call(central_calls())
        if values["max_seconds"]>most:raise ValueError("The longest call can be "+str(most)+" seconds.")
    except (ValueError,TypeError) as exc:
        reason=str(exc) if isinstance(exc,ValueError) and not isinstance(exc,json.JSONDecodeError) else "Invalid call policy format."
        return {"saved":False,"live_enabled":False,"reason":reason}
    try:
        from frappe.utils.password import encrypt
        import secrets
        with attempt_lock(private_dir()):
            existing=load()
            if (existing["revision"] if existing else "")!=revision:
                raise ValueError("Configuration changed; reload before saving")
            if existing and existing["agent"]!=agent:
                raise ValueError("Existing route belongs to another agent")
            fingerprint,public=route(agent)
            # Never store provider secrets in this configuration.
            if public is None:
                raise ValueError("Saved route required")
            if local_contact_mode():
                old_numbers=existing["settings"]["allowed_numbers"] if existing else []
                if values["allowed_numbers"]!=old_numbers:
                    from abenext_engage.live_call_ledger import Ledger
                    from abenext_engage.execution_policy import LIVE_MODE
                    if Ledger(private_dir()).active_calls():
                        return {"saved":False,"live_enabled":False,"reason":"Active or uncertain calls must be reconciled before changing the approved contact."}
                    if frappe.db.exists("DocType","ABX Engage Execution") and frappe.db.exists("ABX Engage Execution",{"mode":LIVE_MODE,"state":["in",["Scheduled","Retry scheduled","Awaiting outcome"]]}):
                        return {"saved":False,"live_enabled":False,"reason":"Review existing callback jobs before changing the approved contact."}
                if approved_contact:
                    from abenext_engage.agent_policy import valid_id
                    if not valid_id(approved_contact):raise ValueError("Invalid master contact")
                    row=frappe.db.get_value("ABX Engage Contact",approved_contact,["status","mobile_number","reference"],as_dict=True)
                    from abenext_engage.e2_api import resolved_contact
                    if values["allowed_numbers"]!=[master_contact_number(resolved_contact(row))]:
                        raise ValueError("Contact mobile changed; reload and select again")
                elif values["allowed_numbers"]!=old_numbers:
                    raise ValueError("Select the approved destination from Contacts")
            unchanged=same_draft(existing,agent,fingerprint,values)
            if not unchanged:
                item={"agent":agent,"route":fingerprint,"settings":values,"revision":secrets.token_hex(16)}
                cipher=encrypt(json.dumps(item,separators=(",",":")))
                if len(cipher)>MAX_POLICY_CIPHER_BYTES:
                    return {"saved":False,"live_enabled":False,"reason":"Approved/blocked numbers exceed encrypted policy storage capacity."}
                store_cipher(path(),cipher)
                if load()!=item:
                    raise ValueError("Configuration read-back failed")
        return {"saved":True,"unchanged":unchanged,**report(agent)}
    except Exception:
        return {"saved":False,"live_enabled":False,"reason":"Draft not confirmed. Check approved numbers, limits, route, transcript setting and revision. Reload before retrying."}
