"""Administrator test preparation and locally armed one-shot test controls."""
import json
import subprocess
import time
from pathlib import Path
import frappe
from abenext_engage.agent_api import require_admin
from abenext_engage.common_voice_api import selected
from abenext_engage.provider_credentials import private_dir,check_provider,read_cipher,store_cipher
from abenext_engage.gemini_setup import protected_post
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.telephone_test_policy import validate,check_request

def route(agent):
    from abenext_engage import twilio_setup_api,gemini_setup
    doc,settings=selected(agent)
    name=doc.get("provider_connection")
    check_provider(name)
    twilio_setup_api.gate();gemini_setup.gate()
    if settings["ai_provider"]!="Google Gemini":
        raise ValueError("Twilio / Gemini saved agent required")
    carrier=twilio_setup_api.load(name)
    return carrier,{"model":settings["ai_model"],"voice":settings["ai_voice"],"language":doc.language,"key":gemini_setup.load()}

@frappe.whitelist(methods=["POST"])
def preflight(agent,plan,recipient_permission=False,charges_confirmed=False,confirmation=None):
    require_admin()
    if not protected_post():
        frappe.throw("Protected HTTPS POST required",frappe.PermissionError)
    try:
        check_request(agent,confirmation,recipient_permission,charges_confirmed)
        from abenext_engage.common_voice_api import site_enabled,runtime
        from abenext_engage.live_admission import stopped
        if not site_enabled() or stopped(private_dir()):
            raise PermissionError("Site preview disabled or operator stop active")
        with attempt_lock(private_dir()):
            carrier,ai=route(agent)
            options=validate(json.loads(plan) if isinstance(plan,str) else plan,carrier["calling_number"])
            stamp=private_dir()/"engage-telephone-test-preflight.last"
            try:
                age=time.time()-float(read_cipher(stamp))
                if not age>=60:
                    raise ValueError("Test preflight cooldown")
            except FileNotFoundError:
                pass
            store_cipher(stamp,str(time.time()))
            script=Path(frappe.get_app_path("abenext_engage")).parent/"media/telephone_test_preflight.py"
            # No test recipient, user audio, saved agent instructions or artifacts
            # are transmitted to providers. Credentials only through stdin.
            raw=subprocess.check_output([str(runtime()),str(script)],input=json.dumps({"carrier":carrier,"ai":ai}),text=True,stderr=subprocess.DEVNULL,timeout=50)
            result=json.loads(raw)
            keys=("carrier_account","carrier_voice_number","gemini_session")
            checks={k:result.get(k) is True for k in keys}
        return {"verified":all(checks.values()),"checks":checks,"plan_valid":True,"direction":options["direction"],
                "seconds":options["seconds"],"call_placed":False,"dispatch_available":False,"live_enabled":False,
                "reason":"Provider readiness checked. No telephone call sent. Separate test runtime acceptance required."}
    except Exception:
        return {"verified":False,"call_placed":False,"dispatch_available":False,"live_enabled":False,
                "reason":"Check saved agent, test number, consent, runtime, stop switch and 60-second preflight cooldown. No call sent."}

def public_state():
    import os
    from abenext_engage.telephone_test_job_policy import root,available
    from abenext_engage.telephone_test_operator import approval,enabled
    from abenext_engage.live_admission import stopped
    from abenext_engage.live_call_ledger import Ledger
    result={"armed":False,"running_or_queued":False,"waiting_for_incoming":False,"stop_requested":False,"history":[],"live_enabled":False}
    try:
        p=root(private_dir())
        result["stop_requested"]=stopped(private_dir()) or os.path.lexists(p/"stop")
        result["running_or_queued"]=os.path.lexists(p/"job.reserved") and not os.path.lexists(p/"result.json")
        if result["running_or_queued"] and not result["stop_requested"] and (p/"ready.json").is_file():
            ready=json.loads(read_cipher(p/"ready.json"))
            result["waiting_for_incoming"]=ready.get("direction")=="incoming" and time.time()<ready.get("expires",0) and not os.path.lexists(p/"attempt.reserved")
        if (p/"result.json").is_file():
            # Result contains only bounded status and technical metrics.
            result["result"]=json.loads(read_cipher(p/"result.json"))
        ledger=Ledger(p)
        if ledger.path.exists():result["history"]=ledger.history()
        a=approval(p)
        if enabled() and available(p) and not result["stop_requested"] and time.time()<a["expires"]:
            result.update(armed=True,direction=a["plan"]["direction"],seconds=a["plan"]["seconds"],agent=a["agent"])
    except Exception:pass
    return result

@frappe.whitelist(methods=["GET"])
def status():
    require_admin()
    return public_state()

@frappe.whitelist(methods=["POST"])
def start(agent,plan,recipient_permission=False,charges_confirmed=False,english_consent=False,confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="START_ONE_ARMED_TEST" or recipient_permission is not True or charges_confirmed is not True or english_consent is not True:
        frappe.throw("Protected explicit test consent required",frappe.PermissionError)
    from abenext_engage.telephone_test_operator import approval,enabled,snapshot
    from abenext_engage.telephone_test_job_policy import root,available,exclusive,verify
    from abenext_engage.live_admission import stopped
    try:
        private=private_dir()
        with attempt_lock(private):
            p=root(private)
            if not enabled() or stopped(private) or not available(p):raise PermissionError("Test not armed")
            c,a,digest=snapshot(agent)
            options=validate(json.loads(plan) if isinstance(plan,str) else plan,c["calling_number"])
            verify(approval(p),agent,options,digest)
            exclusive(p/"job.reserved",{"agent":agent,"expires":time.time()+60})
            frappe.enqueue("abenext_engage.telephone_test_api.run_queued",queue="long",timeout=390,agent=agent)
        return {"queued":True,"reason":"One test queued. Do not repeat. For incoming, wait for runtime then dial the dedicated Twilio number.","live_enabled":False}
    except Exception:
        return {"queued":False,"reason":"Test not confirmed; check exact local approval, consent and history. Do not retry an uncertain request.","live_enabled":False}

def run_queued(agent):
    """Worker only, never whitelisted. Durable reservation precedes carrier request."""
    require_admin()
    from abenext_engage.telephone_test_operator import approval,enabled,snapshot,execute
    from abenext_engage.telephone_test_job_policy import root,exclusive,verify
    from abenext_engage.live_admission import stopped
    from abenext_engage.provider_credentials import read_cipher
    private=private_dir()
    with attempt_lock(private):
        p=root(private)
        job=json.loads(read_cipher(p/"job.reserved"))
        if job.get("agent")!=agent:raise PermissionError("Queue authorization mismatch")
        exclusive(p/"worker.started",{"started":time.time()})
        result={"error":"Test authorization not confirmed","live_enabled":False}
        try:
            import os
            if not time.time()<job.get("expires",0):raise PermissionError("Queue authorization expired")
            if not enabled() or stopped(private) or os.path.lexists(p/"stop"):raise PermissionError("Test stopped")
            arm=approval(p)
            c,a,digest=snapshot(agent)
            plan=validate(arm["plan"],c["calling_number"])
            verify(arm,agent,plan,digest)
            result=execute(private,str(frappe.local.site),{"carrier":c,"ai":a,"plan":plan,"fingerprint":digest,"expires":arm["expires"]})
        finally:
            exclusive(p/"result.json",result)
        return {"finished":True,"live_enabled":False}

@frappe.whitelist(methods=["POST"])
def stop(confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="STOP_ARMED_TELEPHONE_TEST":
        frappe.throw("Protected stop confirmation required",frappe.PermissionError)
    from abenext_engage.telephone_test_job_policy import root,exclusive
    try:
        p=root(private_dir())
        try:exclusive(p/"stop",{"requested":time.time()})
        except FileExistsError:pass
        return {"stop_requested":True,"carrier_termination_confirmed":False,"live_enabled":False}
    except Exception:return {"stop_requested":False,"carrier_termination_confirmed":False,"live_enabled":False}
