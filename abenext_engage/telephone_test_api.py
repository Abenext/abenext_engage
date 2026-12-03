"""Administrator test-readiness check, no dial, no routing, no license bypass."""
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
