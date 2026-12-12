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
        from abenext_engage.live_local_authority import authority
        from abenext_engage.live_runtime_api import local_health
        health=local_health()
        result.update(site=site,route_digest=route["digest"],
                      owner_accepted=frappe.conf.get("abenext_engage_live_owner_acceptance")==acceptance,
                      central_mode=authority(frappe.conf.get("abenext_engage_live_authority"))=="central",
                      media_ready=health["service_reachable"] and health["version_match"] and health["mode"]=="production",
                      review={"language":route["language"],"incoming":route["settings"]["incoming"],
                              "outgoing":route["settings"]["outgoing"],"daily_calls":route["settings"]["daily_calls"],
                              "max_seconds":route["settings"]["max_seconds"],"recording":route["settings"]["recording"],
                              "transcript":route["settings"]["transcript"],"summary":route["settings"]["automatic_summary"],
                              "retention_days":route["settings"]["retention_days"],
                              "public_search":route.get("public_search") is True,
                              "consent_tts_voice":route["consent_tts_voice"]})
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


@frappe.whitelist(methods=["POST"])
def approve_route(agent,route_digest,confirmation=None,consent_accepted=False,charges_accepted=False):
    """Approve the exact signed central route; never bypass trust or persistent stop."""
    require_admin()
    if not protected_post() or confirmation!="APPROVE_SIGNED_CENTRAL_ROUTE" or consent_accepted is not True or charges_accepted is not True:
        frappe.throw("Explicit route, disclosure and charges approval required",frappe.PermissionError)
    try:
        from abenext_engage.live_local_authority import authority
        from abenext_engage.live_route_source import snapshot,flag
        from abenext_engage.live_operator_api import stopped,runtime_state
        from abenext_engage.live_runtime_api import local_health
        from abenext_engage.live_artifact_crypto import load_key
        from abenext_engage.live_call_ledger import Ledger
        from frappe.installer import update_site_config
        with attempt_lock(private_dir()):
            if authority(frappe.conf.get("abenext_engage_live_authority"))!="central" or not flag("abenext_engage_grant_check_enabled") or stopped():
                raise PermissionError("Current central authorization required")
            health=local_health()
            if not (health["service_reachable"] and health["version_match"] and health["mode"]=="production"):
                raise PermissionError("Matching production service required")
            load_key(private_dir())
            if Ledger(private_dir()).active_calls():
                raise PermissionError("Active or uncertain calls require reconciliation")
            site,route,acceptance=snapshot()
            if route["agent"]!=agent or route["digest"]!=route_digest:
                raise ValueError("Route changed; review again")
            central,public=config()
            auth=load_auth()
            grant=fetch_grant(central,public,auth,site,route_digest,route["settings"])
            if snapshot()!=(site,route,acceptance) or config()!=(central,public) or load_auth()!=auth or stopped():
                raise PermissionError("Route or trust changed")
            # Approval is bound to exact settings and signed grant. No local-owner fallback.
            update_site_config("abenext_engage_live_owner_acceptance",acceptance)
            update_site_config("abenext_engage_live_runtime_enabled",1)
        return {"approved":True,"live_enabled":runtime_state().get("live_enabled") is True,
                "expires":grant["expires"],"reason":"Exact route approved. Refresh runtime status before calling; no outgoing call was started."}
    except Exception:
        return {"approved":False,"reason":"Approval not confirmed. Review signed grant, disclosure, service health and active calls."}


def staging_grant_check(confirmation=None):
    """CLI-only real central handshake, with no activation or provider traffic."""
    require_admin()
    if (getattr(frappe.local,"request",None) or str(frappe.local.site).lower().rstrip(".")=="abenext.com"
            or confirmation!="VERIFY_STAGING_CENTRAL_GRANT"
            or type(frappe.conf.get("abenext_engage_grant_check_enabled")) is not int
            or frappe.conf.get("abenext_engage_grant_check_enabled")!=1):
        raise PermissionError("Explicit staging CLI grant verification required")
    from abenext_engage.live_phone_policy import defaults
    from abenext_engage.live_authorization_policy import check_settings
    site=str(frappe.local.site)
    central,public=config()
    auth=load_auth()
    digest=hashlib.sha256(("abenext-engage-staging-check:"+site).encode()).hexdigest()
    minimum={**defaults(),"daily_calls":1,"max_seconds":30}
    grant=fetch_grant(central,public,auth,site,digest,minimum)
    if config()!=(central,public) or load_auth()!=auth:
        raise PermissionError("Trust changed")
    options=defaults()
    options["max_seconds"]=grant["max_seconds"]
    options["daily_calls"]=grant["max_daily_calls"]
    check_settings(grant,options)
    try:
        check_settings(grant,{**options,"max_seconds":grant["max_seconds"]+1})
    except ValueError:
        pass
    else:raise RuntimeError("Over-limit settings accepted")
    return {"signed_grant_verified":True,"site":site,"directions":grant["directions"],
            "max_daily_calls":grant["max_daily_calls"],"max_seconds":grant["max_seconds"],
            "expires":grant["expires"],"over_limit_rejected":True,
            "activation_changed":False,"external_calls":0}


# V2 site state, independent of old route-grant credentials. No network access
# during offline evaluation. Atomic encrypted file storage, with monotonic state.
def _v2_path():
    return private_dir()/"engage-licensing-v2.enc"

def _v2_lock():
    import os,fcntl
    from contextlib import contextmanager
    @contextmanager
    def held():
        fd=os.open(private_dir()/"engage-licensing-v2.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"a") as stream:
            fcntl.flock(stream,fcntl.LOCK_EX)
            yield
    return held()

def _v2_load():
    import os,stat
    from frappe.utils.password import decrypt
    try:
        fd=os.open(_v2_path(),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    except FileNotFoundError:return None
    with os.fdopen(fd,"rb") as stream:
        st=os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077 or st.st_size>524288:
            raise ValueError("Unsafe licensing state")
        data=json.loads(decrypt(stream.read(524289).decode("ascii")))
    if not isinstance(data,dict):raise ValueError("Invalid licensing state")
    return data

def _v2_save(data):
    import os,tempfile
    from frappe.utils.password import encrypt
    raw=encrypt(json.dumps(data,separators=(",",":"),sort_keys=True)).encode("ascii")
    if len(raw)>524288:raise ValueError("Licensing state too large")
    fd,tmp=tempfile.mkstemp(prefix=".engage-licensing-v2-",dir=private_dir())
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,_v2_path())
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def _v2_me(data):
    import re
    from abenext_engage.engage_license_client import Installation
    site=str(frappe.local.site)
    if not re.fullmatch(r"(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]",site):
        raise ValueError("Public site domain required")
    return Installation("abenext_engage",site,data["installation_id"])

def initialize_v2():
    import uuid
    with _v2_lock():
        data=_v2_load()
        if data is None:
            data={"installation_id":str(uuid.uuid4()),"last_seen_issued_at":0,"epoch":0}
            _v2_me(data)
            _v2_save(data)
        return data["installation_id"]

def _v2_identity(data):
    from abenext_engage import __version__
    me=_v2_me(data)
    return {"product":me.product,"site_domain":me.site_domain,"installation_id":me.installation_id,"app_version":__version__}

def _v2_accept(data,envelope,keys):
    import time
    from abenext_engage.engage_license_client import verify_envelope,evaluate_entitlement
    p=verify_envelope(envelope,keys,"entitlement")
    me=_v2_me(data)
    if (p["product"],p["site_domain"],p["installation_id"],p["aud"],p["licence_id"])!=(me.product,me.site_domain,me.installation_id,me.installation_id,data["licence_id"]):
        raise ValueError("Entitlement identity mismatch")
    if p["issued_at"]<data.get("last_seen_issued_at",0) or p["revocation_epoch"]<data.get("epoch",0):
        raise ValueError("Stale entitlement")
    if p["issued_at"]>time.time()+300 or not p["issued_at"]<=p["refresh_after"]<=p["offline_valid_until"]<=p["issued_at"]+7*86400:
        raise ValueError("Invalid entitlement lifetime")
    if p["state"] not in ("active","grace","read_only"):raise ValueError("Invalid entitlement state")
    evaluate_entitlement(envelope,keys,me,last_seen_issued_at=data.get("last_seen_issued_at",0))
    data.update(entitlement=envelope,keys=keys,last_seen_issued_at=p["issued_at"],epoch=p["revocation_epoch"])
    _v2_save(data)

def offline_state():
    from abenext_engage.engage_license_client import evaluate_entitlement,LicenceState
    try:
        data=_v2_load()
        if not data:return LicenceState("read_only","no_entitlement",True,False,0)
        keys={k:v for k,v in data.get("keys",{}).items() if not k.startswith("test-")}
        return evaluate_entitlement(data.get("entitlement"),keys,_v2_me(data),last_seen_issued_at=data.get("last_seen_issued_at",0))
    except Exception:return LicenceState("read_only","invalid_entitlement",True,False,0)

def require_writable():
    if offline_state().state=="read_only":
        frappe.throw("Abenext Engage licence is read-only. Check licence or renew.",frappe.PermissionError)

@frappe.whitelist(methods=["GET"])
def v2_status():
    require_admin()
    state=vars(offline_state())
    try:
        data=_v2_load() or {}
        state["activated"]=bool(data.get("licence_id"))
        if state["reason"] not in ("invalid_entitlement","no_entitlement"):
            p=data["entitlement"]["payload"]
            state.update(plan=p["plan"],paid_through=p["paid_through"],grace_until=p["grace_until"],meters=p["meters"])
    except Exception:pass
    return state

def guard_document(doc,method=None):
    """Only Engage business documents; no ERPNext/Frappe changes."""
    if str(doc.doctype).startswith("ABX Engage "):
        require_writable()

def guard_request():
    """Block Engage RPC mutation before the whitelisted handler is invoked."""
    request=getattr(frappe.local,"request",None)
    if request is None:return
    cmd=str((getattr(frappe.local,"form_dict",None) or {}).get("cmd") or "")
    path=str(getattr(request,"path",""))
    for prefix in ("/api/method/","/api/v2/method/","/api/v1/method/"):
        if path.startswith(prefix):
            cmd=path[len(prefix):];break
    if not cmd.startswith("abenext_engage."):return
    allowed={"abenext_engage.engage_license_api.v2_activate","abenext_engage.engage_license_api.v2_refresh",
             "abenext_engage.live_operator_api.end_call","abenext_engage.live_operator_api.disable_live"}
    if cmd in allowed:return
    if cmd.startswith("abenext_engage.engage_license_api.") and cmd.rsplit(".",1)[-1] in ("configure","verify","approve_route"):
        frappe.throw("Legacy licence setup retired. Use Licensing v2.",frappe.PermissionError)
    if str(request.method).upper() not in ("GET","HEAD","OPTIONS"):
        require_writable()

@frappe.whitelist(methods=["POST"])
def v2_activate(activation_code):
    require_admin()
    if not protected_post():frappe.throw("Protected activation required",frappe.PermissionError)
    import re,time,secrets
    from abenext_engage.engage_license_client import v2_request,v2_trusted_keys
    if not isinstance(activation_code,str) or not re.fullmatch(r"ABX-ENGA-(?:[0-9A-HJKMNP-TV-Z]{4}-){2}[0-9A-HJKMNP-TV-Z]{4}",activation_code):
        return {"ok":False,"reason":"Invalid Engage activation code"}
    try:
        initialize_v2()
        with _v2_lock():
            data=_v2_load()
            if data.get("licence_id"):return {"ok":False,"reason":"Installation already activated; check licence"}
            body={**_v2_identity(data),"activation_code":activation_code,"frappe_version":str(frappe.__version__)[:40],"timestamp":int(time.time()),"nonce":secrets.token_urlsafe(18)}
            reply=v2_request("activate",body)
            if reply.get("ok") is not True:return {"ok":False,"reason":"Activation not accepted by Central Server"}
            licence=reply["licence_id"];secret=reply["signing_secret"]
            if not re.fullmatch(r"ABX-LIC-[0-9]{10}",licence) or not isinstance(secret,str) or not 43<=len(secret)<=128:raise ValueError("Invalid activation credentials")
            data.update(licence_id=licence,signing_secret=secret)
            _v2_accept(data,reply["entitlement"],v2_trusted_keys(reply["keys"]))
        return {"ok":True,**vars(offline_state())}
    except Exception:return {"ok":False,"reason":"Activation unconfirmed. Contact Abenext before requesting another code."}

def refresh_v2(force=False):
    from abenext_engage.engage_license_client import v2_request,v2_trusted_keys
    if not force and not offline_state().needs_refresh:return vars(offline_state())
    try:
        with _v2_lock():
            data=_v2_load()
            if not data or not data.get("licence_id"):return vars(offline_state())
            reply=v2_request("entitlement",_v2_identity(data),data)
            if reply.get("entitlement"):
                keys=v2_trusted_keys(v2_request("keys")["keys"])
                _v2_accept(data,reply["entitlement"],keys)
    except Exception:pass # Keep last valid signed state on network failure.
    return vars(offline_state())

@frappe.whitelist(methods=["POST"])
def v2_refresh():
    require_admin()
    if not protected_post():frappe.throw("Protected refresh required",frappe.PermissionError)
    refresh_v2(force=True)
    return v2_status()


# Durable v2 operation journal. Only digests and signed grant metadata are stored;
# no phone numbers, message bodies or provider credentials are written here.
def _operation_db():
    import sqlite3
    from abenext_engage.live_call_ledger import _protected
    from contextlib import contextmanager
    @contextmanager
    def transaction():
        path=private_dir()/"engage-v2-operations.sqlite3"
        _protected(path)
        db=sqlite3.connect(str(path),timeout=15,isolation_level=None)
        db.row_factory=sqlite3.Row
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS operations(
                operation_id TEXT PRIMARY KEY, binding TEXT NOT NULL,
                envelope TEXT, state TEXT NOT NULL, outcome TEXT, units_used INTEGER,
                settlement TEXT)""")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:db.close()
    return transaction()

def _operation_binding(feature,action,operation_id,scope,payload,meter,units):
    import re
    from abenext_engage.engage_license_client import canonical
    allowed={
        "engage.calls_incoming":({"receive","call"},"telephony.seconds"),
        "engage.calls_outgoing":({"call","schedule"},"telephony.seconds"),
        "engage.voice_preview":({"ai_draft"},"ai.units"),
        "engage.chat_preview":({"ai_draft"},"ai.units"),
        "engage.call_review":({"ai_draft"},"ai.units"),
        "engage.messages":({"receive","send"},"messages.count"),
        "engage.provider_verification":({"sync"},None),
    }
    if feature not in allowed or action not in allowed[feature][0] or meter!=allowed[feature][1]:
        raise ValueError("Unknown operation feature, action or meter")
    if not isinstance(operation_id,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{8,128}",operation_id):
        raise ValueError("Stable operation ID required")
    if not isinstance(scope,str) or not re.fullmatch(r"[0-9a-f]{64}",scope):
        raise ValueError("Scope digest required")
    if type(units) is not int or not 0<=units<=100000 or (meter is None and units!=0) or (meter is not None and units==0):
        raise ValueError("Invalid reservation units")
    return {"feature":feature,"action":action,"operation_id":operation_id,
            "scope_digest":scope,"payload_digest":hashlib.sha256(canonical(payload)).hexdigest(),
            "meter":meter,"units":units}

def _grant_check(data,envelope,binding):
    from abenext_engage.engage_license_client import check_grant
    keys={k:v for k,v in data.get("keys",{}).items() if not k.startswith("test-")}
    p=check_grant(envelope,keys,_v2_me(data),feature=binding["feature"],action=binding["action"],
        operation_id=binding["operation_id"],scope=binding["scope_digest"],payload=binding["payload_digest"],
        current_epoch=data["epoch"])
    if (p["licence_id"]!=data["licence_id"] or p["customer_id"]!=data["entitlement"]["payload"]["customer_id"]
            or p["meter"]!=binding["meter"] or p["units"]!=binding["units"]):
        raise ValueError("Grant reservation mismatch")
    return p

def reserve_operation(feature,action,operation_id,scope,payload,*,meter=None,units=0):
    """Request or renew a reserved grant; never retry a started operation."""
    from abenext_engage.engage_license_client import v2_request
    binding=_operation_binding(feature,action,operation_id,scope,payload,meter,units)
    encoded=json.dumps(binding,sort_keys=True,separators=(",",":"))
    with _v2_lock():
        require_writable()
        data=_v2_load()
        if feature not in data["entitlement"]["payload"]["features"]:raise PermissionError("Feature not entitled")
        with _operation_db() as db:
            row=db.execute("SELECT * FROM operations WHERE operation_id=?",(operation_id,)).fetchone()
            if row and (row["binding"]!=encoded or row["state"]!="reserved"):
                raise PermissionError("Operation conflict or prior dispatch; reconcile, never repeat")
            if not row:
                db.execute("INSERT INTO operations(operation_id,binding,state) VALUES(?,?,'reserved')",(operation_id,encoded))
        # The journal is durable even if the grant response is lost. Retrying
        # this request is safe because the central operation ID stays unchanged.
        body={k:v for k,v in _v2_identity(data).items() if k!="app_version"}
        body.update({k:v for k,v in binding.items() if k not in ("meter","units") or meter is not None})
        reply=v2_request("grant",body,data)
        if reply.get("ok") is not True:
            if reply.get("entitlement"):
                _v2_accept(data,reply["entitlement"],data["keys"])
            raise PermissionError("Central usage grant refused")
        envelope=reply["grant"]
        p=_grant_check(data,envelope,binding)
        with _operation_db() as db:
            if row and row["envelope"]:
                previous=json.loads(row["envelope"])["payload"]
                if (previous["grant_id"],previous["reservation_id"])!=(p["grant_id"],p["reservation_id"]):
                    raise PermissionError("Central reservation identity changed")
            db.execute("UPDATE operations SET envelope=? WHERE operation_id=?",(json.dumps(envelope),operation_id))
        return {"grant_id":p["grant_id"],"expires_at":p["expires_at"]}

def claim_operation(feature,action,operation_id,scope,payload,*,meter=None,units=0):
    """Immediately before external I/O, verify again and persist a one-use claim.
    A crash after the claim is uncertain, not permission to dispatch again."""
    binding=_operation_binding(feature,action,operation_id,scope,payload,meter,units)
    with _v2_lock():
        require_writable()
        data=_v2_load()
        with _operation_db() as db:
            row=db.execute("SELECT * FROM operations WHERE operation_id=?",(operation_id,)).fetchone()
            if not row or row["state"]!="reserved" or json.loads(row["binding"])!=binding or not row["envelope"]:
                raise PermissionError("Unclaimed exact reservation required")
            p=_grant_check(data,json.loads(row["envelope"]),binding)
            db.execute("UPDATE operations SET state='started' WHERE operation_id=?",(operation_id,))
        return p["grant_id"]

def settle_operation(operation_id,outcome,units_used=None):
    """Settlement remains available in read-only and after grant expiry.
    Persist the requested outcome before network I/O; retry settlement, never
    the external operation. Unknown can later resolve with authenticated evidence."""
    from abenext_engage.engage_license_client import v2_request
    if outcome not in ("used","unused","unknown"):raise ValueError("Invalid outcome")
    if outcome=="used":
        if type(units_used) is not int or not 0<=units_used<=100000:raise ValueError("Actual usage required")
    elif units_used is not None:raise ValueError("Unexpected units")
    with _v2_lock():
        data=_v2_load()
        if not data or not data.get("licence_id"):raise PermissionError("Settlement credentials unavailable")
        with _operation_db() as db:
            row=db.execute("SELECT * FROM operations WHERE operation_id=?",(operation_id,)).fetchone()
            if not row or not row["envelope"]:raise ValueError("Unknown grant")
            if row["state"]=="reserved" and outcome!="unused":raise ValueError("Operation was not claimed")
            if row["outcome"] and (row["outcome"],row["units_used"])!=(outcome,units_used):
                if row["outcome"]!="unknown" or row["state"]!="held_for_reconciliation":
                    raise PermissionError("Conflicting settlement; reconcile prior outcome first")
            if row["settlement"] and (row["outcome"],row["units_used"])==(outcome,units_used):
                return json.loads(row["settlement"])
            grant=json.loads(row["envelope"])["payload"]
            db.execute("UPDATE operations SET state='settling',outcome=?,units_used=?,settlement=NULL WHERE operation_id=?",(outcome,units_used,operation_id))
        body={k:v for k,v in _v2_identity(data).items() if k!="app_version"}
        body.update(grant_id=grant["grant_id"],operation_id=operation_id,outcome=outcome)
        if units_used is not None:body["units_used"]=units_used
        reply=v2_request("settle",body,data)
        expected={"used":"settled","unused":"released","unknown":"held_for_reconciliation"}[outcome]
        if reply.get("ok") is not True or reply.get("grant_id")!=grant["grant_id"] or reply.get("reservation")!=expected:
            raise PermissionError("Settlement unconfirmed; retry settlement only")
        with _operation_db() as db:
            db.execute("UPDATE operations SET state=?,settlement=? WHERE operation_id=?",(expected,json.dumps(reply),operation_id))
        return reply


def licensed_provider_call(feature, identity, scope, payload, invoke, *, action="ai_draft", meter="ai.units", units=1, confirmed=None):
    """Internal adapter boundary. Hash operation identity and payload locally.
    One proposed AI unit per provider invocation; registry approval is required.
    Never repeat a claimed operation, even when its response or settlement is lost.
    """
    from abenext_engage.engage_license_client import canonical, scope_digest
    operation_id="engage:"+hashlib.sha256(canonical([feature,identity])).hexdigest()
    binding=(feature,action,operation_id,scope_digest("engage",scope),payload)
    reserve_operation(*binding,meter=meter,units=units)
    claim_operation(*binding,meter=meter,units=units)
    try:
        result=invoke()
        known=confirmed(result) if confirmed else False
    except BaseException:
        try:settle_operation(operation_id,"unknown")
        except Exception:pass
        raise
    # A result validator must independently confirm provider acceptance.
    # Settlement failure does not authorize retrying the external operation.
    try:
        if known:settle_operation(operation_id,"used",units)
        else:settle_operation(operation_id,"unknown")
    except Exception:pass
    return result

def confirmed_ai_process(result):
    data=json.loads(result.stdout)
    return isinstance(data,dict) and data.get("verified") is True
