"""Isolated administrator GUI, exact operator-approved route, no arbitrary dial."""
import hashlib
import hmac
import json
import os
import time
import frappe
from abenext_engage.agent_api import require_admin
from abenext_engage.proof import test_gate,DT,run_saved_agent
from abenext_engage.telephone_agent_setup import payload
from abenext_engage.provider_credentials import private_dir,read_cipher
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.gemini_setup import protected_post
from abenext_engage.twilio_setup_policy import masked

def gate():
    test_gate()
    flag=frappe.conf.get("abenext_engage_isolated_telephone_gui")
    if type(flag) is not int or flag!=1:
        raise ValueError("Operator GUI test not enabled")

def marker():
    return private_dir()/"engage-telephone-gui.attempt"

def fingerprint(config):
    return hashlib.sha256(json.dumps(config,sort_keys=True,separators=(",",":")).encode()).hexdigest()

@frappe.whitelist(methods=["GET"])
def status(agent):
    require_admin()
    try:
        gate()
        config=payload(agent)
        reserved=marker().exists() or bool(frappe.db.count(DT))
        return {"ready":not reserved,"inbound":config.get("inbound_authorized") is True,"outbound":True,
                "from_number":masked(config["from_number"]),"test_number":masked(config["to_number"]),
                "model":config["model"],"voice":config["voice"],"language":config["language"],
                "recording":config.get("recording_enabled") is True,"transcript":config.get("transcript_enabled") is True,
                "greeting":config.get("automatic_greeting") is True,"max_seconds":config["max_seconds"],
                "reserved":reserved,"live_enabled":False,"reason":"Attempt reserved; review Call History and carrier before any further action." if reserved else "Local authorization valid. Dedicated proxy and carrier acceptance still required."}
    except Exception:
        return {"ready":False,"live_enabled":False,"reason":"Isolated site, operator policy, saved credentials and matching agent required. Commercial calling locked."}

@frappe.whitelist(methods=["POST"])
def start(agent,direction,confirmation=None,artifact_confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="AUTHORIZE_GUI_ISOLATED_CALL" or direction not in ("inbound","outbound"):
        frappe.throw("Explicit isolated call consent required",frappe.PermissionError)
    try:
        gate()
        with attempt_lock(private_dir()):
            config=payload(agent)
            if direction=="inbound" and config.get("inbound_authorized") is not True:
                raise ValueError("Inbound not authorized")
            if (config.get("recording_enabled") or config.get("transcript_enabled")) and artifact_confirmation!="AUTHORIZE_GUI_CALL_ARTIFACTS":
                raise ValueError("Separate artifact consent required")
            if frappe.db.count(DT):
                raise ValueError("Attempt already exists")
            record={"agent":agent,"direction":direction,"digest":fingerprint(config),"expires":time.time()+60}
            fd=os.open(marker(),os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"w") as stream:
                json.dump(record,stream)
                stream.flush()
                os.fsync(stream.fileno())
            frappe.enqueue("abenext_engage.telephone_wizard_api.run_queued",queue="long",timeout=360,agent=agent,direction=direction)
        return {"queued":True,"reason":"One isolated attempt queued. Check Call History and carrier; do not repeat uncertain calls."}
    except Exception:
        return {"queued":False,"reason":"Request not confirmed. Check operator authorization, separate consent and existing attempt. Do not retry an uncertain request."}

def run_queued(agent,direction):
    gate()
    record=json.loads(read_cipher(marker()))
    if record.get("agent")!=agent or record.get("direction")!=direction or not time.time()<record.get("expires",0):
        raise RuntimeError("Queued authorization expired or mismatched")
    if not hmac.compare_digest(record["digest"],fingerprint(payload(agent))):
        raise RuntimeError("Authorized route changed")
    # The underlying runner repeats site gate, policy checks and durable DB reservation.
    return run_saved_agent(agent,direction,confirmation="AUTHORIZE_SAVED_AGENT_ISOLATED_CALL")
