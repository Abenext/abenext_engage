"""Protected administrator controls. Production dispatch stays denied pending approved entitlement."""
import os
import frappe
from abenext_engage.agent_api import require_admin
from abenext_engage.provider_credentials import private_dir
from abenext_engage.gemini_setup import protected_post
from abenext_engage.live_phone_api import load,route
from abenext_engage.e1_policy import attempt_lock

def stop_path():
    return private_dir()/"engage-live-stop"

def stopped():
    # Any object at this exact path blocks future activation; no automatic resume.
    return os.path.lexists(stop_path())

@frappe.whitelist(methods=["POST"])
def stop(confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="DISABLE_ENGAGE_LIVE_CALLING":
        frappe.throw("Protected stop authorization required",frappe.PermissionError)
    with attempt_lock(private_dir()):
        path=stop_path()
        if not os.path.lexists(path):
            fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as stream:
                stream.write(b"stopped\n");stream.flush();os.fsync(stream.fileno())
    return {"stop_requested":True,"live_enabled":False,"active_call_termination_confirmed":False}

@frappe.whitelist(methods=["POST"])
def outgoing_preflight(agent,number,revision,contact_permission=False,charges_confirmed=False):
    require_admin()
    if not protected_post():
        frappe.throw("Protected outgoing request required",frappe.PermissionError)
    try:
        saved=load()
        fingerprint,_=route(agent)
        if not saved or saved["agent"]!=agent or saved["revision"]!=revision or saved["route"]!=fingerprint:
            raise ValueError("Saved route changed")
        if not saved["settings"]["outgoing"] or number not in saved["settings"]["allowed_numbers"]:
            raise ValueError("Destination not approved")
        if contact_permission is not True or charges_confirmed is not True:
            raise ValueError("Explicit confirmations required")
        return {"validated":True,"submitted":False,"live_enabled":False,"stop_requested":stopped(),
                "reason":"Destination and confirmations checked locally. No call sent: central entitlement and production route acceptance pending."}
    except Exception:
        return {"validated":False,"submitted":False,"live_enabled":False,"reason":"Save the outgoing configuration and approved number, then confirm permission and charges."}
