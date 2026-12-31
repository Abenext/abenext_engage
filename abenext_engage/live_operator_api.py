"""Protected administrator controls. Production dispatch stays denied pending approved entitlement."""
import os
import frappe
from abenext_engage.agent_api import require_admin
from abenext_engage.provider_credentials import private_dir
from abenext_engage.gemini_setup import protected_post
from abenext_engage.live_phone_api import load,route
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.live_phone_policy import permits,master_contact_number
from abenext_engage.agent_policy import valid_id
from abenext_engage.live_admission import stopped as private_stopped

def stop_path():
    return private_dir()/"engage-live-stop"

def stopped():
    # Any object at this exact path blocks future activation; no automatic resume.
    return private_stopped(private_dir())

@frappe.whitelist(methods=["POST"])
def stop(confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="DISABLE_ENGAGE_LIVE_CALLING":
        frappe.throw("Protected stop authorization required",frappe.PermissionError)
    # Do not wait on the shared credential/network-check lock to stop.
    path=stop_path()
    try:
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as stream:
            stream.write(b"stopped\n");stream.flush();os.fsync(stream.fileno())
        directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory)
        finally:os.close(directory)
    except FileExistsError:
        pass
    return {"stop_requested":True,"live_enabled":False,"active_call_termination_confirmed":False}

@frappe.whitelist(methods=["POST"])
def outgoing_preflight(agent,number,revision,contact_permission=False,charges_confirmed=False,contact_id=None):
    require_admin()
    if not protected_post():
        frappe.throw("Protected outgoing request required",frappe.PermissionError)
    try:
        saved=load()
        fingerprint,_=route(agent)
        if not saved or saved["agent"]!=agent or saved["revision"]!=revision or saved["route"]!=fingerprint:
            raise ValueError("Saved route changed")
        if stopped():raise ValueError("Operator stop requested")
        if selected_contact_number(contact_id)!=number or not permits(saved["settings"],"outgoing",number):
            raise ValueError("Destination not approved")
        if contact_permission is not True or charges_confirmed is not True:
            raise ValueError("Explicit confirmations required")
        runtime=runtime_state()
        return {"validated":True,"submitted":False,"live_enabled":runtime.get("live_enabled") is True,"stop_requested":stopped(),
                "reason":"Destination and confirmations checked locally. No call sent." if runtime.get("live_enabled") else "Destination checked; authorized production runtime unavailable."}
    except Exception:
        return {"validated":False,"submitted":False,"live_enabled":False,"reason":"Save the outgoing configuration and approved number, then confirm permission and charges."}

def selected_contact_number(contact_id):
    if not valid_id(contact_id):
        raise ValueError("Select an active Engage contact")
    row=frappe.db.get_value("ABX Engage Contact",contact_id,["status","mobile_number","reference"],as_dict=True)
    from abenext_engage.e2_api import resolved_contact
    return master_contact_number(resolved_contact(row))

def calling_time(number,saved):
    """Local time where the phone rings, so nobody is called at night by mistake."""
    import datetime as dt
    from zoneinfo import ZoneInfo
    from abenext_engage.calling_hours import SETTING,hours,is_open,zone_for
    try:zone=zone_for(number,saved)
    except ValueError:return {"zone":None,"working":False,"hours":None}
    now=dt.datetime.now(dt.timezone.utc)
    span=hours(frappe.conf.get(SETTING))
    return {"zone":zone,"working":is_open(now,zone,span),"hours":"%02d:00–%02d:00"%span}

@frappe.whitelist(methods=["GET"])
def contact_options(agent,revision):
    """Use the same site contact master as scheduled callbacks."""
    require_admin()
    saved=load()
    fingerprint,_=route(agent)
    if not saved or saved["agent"]!=agent or saved["revision"]!=revision or saved["route"]!=fingerprint or not saved["settings"]["outgoing"]:
        frappe.throw("Current saved outgoing configuration required",frappe.PermissionError)
    if not frappe.db.exists("DocType","ABX Engage Contact"):
        return {"rows":[],"reason":"Engage contact directory unavailable."}
    rows=frappe.get_list("ABX Engage Contact",filters={"status":"Active"},
                         fields=["name","contact_name","status","mobile_number","reference","timezone"],
                         order_by="modified desc, name asc",limit_page_length=100)
    result=[]
    for row in rows:
        try:number=selected_contact_number(row.name)
        except ValueError:continue
        if permits(saved["settings"],"outgoing",number):
            local=calling_time(number,row.timezone)
            result.append({"name":row.name,"label":str(row.contact_name)[:140],"number":number,**local})
    return {"rows":result,"reason":"Select an eligible active contact. Selection is not consent."}

def runtime_state():
    from abenext_engage.live_control import exchange
    try:
        data=exchange(private_dir(),{"action":"status"},timeout=3)
        from abenext_engage import __version__
        if data.get("site")!=str(frappe.local.site) or data.get("version")!=__version__:raise ValueError("Runtime identity mismatch")
        if data.get("live_enabled") is True and not stopped():return data
        return {**data,"live_enabled":False,"dispatch_available":False}
    except Exception:return {"live_enabled":False,"dispatch_available":False,"active":[],"stop_requested":stopped()}

@frappe.whitelist(methods=["GET"])
def call_state():
    require_admin()
    return runtime_state()

@frappe.whitelist(methods=["POST"])
def start_call(agent,number,revision,request_id,contact_permission=False,charges_confirmed=False,confirmation=None,contact_id=None):
    require_admin()
    if not protected_post() or confirmation!="AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES" or contact_permission is not True or charges_confirmed is not True:
        frappe.throw("Protected call permission and charges confirmation required",frappe.PermissionError)
    from abenext_engage.live_control import exchange
    from abenext_engage.live_call_ledger import REQUEST
    try:
        saved=load()
        fingerprint,_=route(agent)
        if (stopped() or not saved or saved["agent"]!=agent or saved["revision"]!=revision or saved["route"]!=fingerprint
                or selected_contact_number(contact_id)!=number or not permits(saved["settings"],"outgoing",number) or not isinstance(request_id,str) or not REQUEST.fullmatch("out:"+request_id)):
            raise PermissionError("Exact saved route and request required")
        from abenext_engage.live_call_ledger import Ledger
        Ledger(private_dir()).note_contact("out:"+request_id,contact_id)
        return exchange(private_dir(),{"action":"start","agent":agent,"revision":revision,"number":number,"request":request_id,
                     "contact_permission":True,"charges_confirmed":True,"confirmation":confirmation},timeout=40)
    except Exception:return {"submitted":False,"uncertain":True,"reason":"Call submission not confirmed; review history before retrying."}

@frappe.whitelist(methods=["POST"])
def end_call(request_id,confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="END_KNOWN_LIVE_CALL":
        frappe.throw("Protected call stop required",frappe.PermissionError)
    from abenext_engage.live_control import exchange
    try:return exchange(private_dir(),{"action":"end","request":request_id,"confirmation":confirmation},timeout=5)
    except Exception:return {"stop_requested":False,"carrier_termination_confirmed":False}


@frappe.whitelist(methods=["GET"])
def renewal_status(agent=None):
    require_admin()
    import datetime as dt
    from abenext_engage import live_renewal as renewal
    from abenext_engage.live_runtime_api import local_health
    from abenext_engage.live_route_source import readiness
    health=local_health()
    state=runtime_state()
    result={"available":False,"renewal_enabled":renewal.enabled(),"runtime_reachable":health["service_reachable"],
            "runtime_version_match":health["version_match"],"live_enabled":state.get("live_enabled") is True,
            "stop_requested":stopped(),"expires":None,"duration_minutes":renewal.MINUTES,
            "active_calls":None,"reason":"Select the accepted saved agent."}
    try:
        from abenext_engage.live_call_ledger import Ledger
        result["active_calls"]=len(Ledger(private_dir()).active_calls())
        result["expires"]=renewal.effective_until()
        end=renewal.expiry(result["expires"]) if result["expires"] else None
        result["expired"]=not end or end<=dt.datetime.now(dt.timezone.utc)
        if not agent:
            return result
        site,route,acceptance,options,old=renewal.review(agent)
        result.update(acceptance=acceptance,expires=old,number=options["allowed_numbers"][0],
                      daily_calls=options["daily_calls"],max_seconds=options["max_seconds"],
                      consent_language=route.get("consent_language",route["language"]))
        if not result["expired"]:
            result["reason"]="Current authorization is still active. Renewal is available after expiry."
        else:
            result.update(available=True,reason="Review the same approved route and authorize one new 90-minute session.")
    except PermissionError as exc:
        allowed={"One-time owner setup required","Persistent stop request requires operator review","Saved route changed; new owner acceptance required","Owner runtime and consent acceptance required","Active or uncertain call requires reconciliation","Existing callback jobs require review before renewal","Install or start the matching standby media service first","Renewal does not match the accepted route"}
        result["reason"]=str(exc) if str(exc) in allowed else "Renewal unavailable; verify exact owner-approved configuration."
    except Exception:
        result["reason"]="Renewal status unavailable; verify local configuration."
    return result

@frappe.whitelist(methods=["POST"])
def renew_authorization(agent,acceptance,expected_until=None,confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="RENEW_SAME_OWNER_ROUTE_90_MINUTES":
        frappe.throw("Explicit owner renewal required",frappe.PermissionError)
    from abenext_engage.live_renewal import renew
    try:
        end=renew(agent,acceptance,expected_until)
        return {"renewed":True,"expires":end,"external_dispatches":0,
                "reason":"Owner authorization renewed. Refresh service status before scheduling or calling."}
    except Exception:
        return {"renewed":False,"external_dispatches":0,
                "reason":"Renewal not confirmed. Refresh status; do not retry blindly."}
