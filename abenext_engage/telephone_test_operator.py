"""Administrator bench CLI only; never whitelisted. No Central License setup."""
import hashlib
import json
import subprocess
from pathlib import Path
import frappe
from abenext_engage.agent_api import require_admin
from abenext_engage.telephone_test_api import route
from abenext_engage.telephone_test_policy import validate
from abenext_engage.provider_credentials import private_dir
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.live_authorization_policy import canonical

def agents():
    require_admin()
    return [{"name":r.name,"agent_name":r.agent_name,"language":r.language} for r in frappe.get_all("ABX Engage Agent",filters={"status":"Draft"},fields=["name","agent_name","language"],limit_page_length=100)]

def run(agent,number,confirmation=None,seconds=60,mode="probe"):
    require_admin()
    if mode not in ("probe","call") or confirmation!=("AUTHORIZE_ONE_OUTBOUND_TEST_WITH_CHARGES_AND_ENGLISH_CONSENT" if mode=="call" else "CHECK_TEST_PROXY_AND_PROVIDER"):
        raise PermissionError("Explicit operator confirmation required")
    flag=frappe.conf.get("abenext_engage_telephone_test_enabled")
    if type(flag) is not int or flag!=1:
        raise PermissionError("Explicit site operator test enablement required")
    private=private_dir()
    with attempt_lock(private):
        c,a=route(agent)
        plan=validate({"number":number,"direction":"outgoing","seconds":seconds,"greeting":True,
                  "recording":False,"transcript":False,"summary":False,"artifact_consent":False},c["calling_number"])
        # Route digest binds exact saved credential snapshot, never returned.
        payload={"carrier":c,"ai":a,"plan":plan,"fingerprint":hashlib.sha256(canonical({"agent":agent,"carrier":c,"ai":a})).hexdigest()}
        script=Path(frappe.get_app_path("abenext_engage")).parent/"media/telephone_test_run.py"
        args=[str(private/"engage-e1-venv/bin/python"),str(script),"--private",str(private),"--site",str(frappe.local.site)]
        if mode=="call":args.append("--run-authorized-test")
        try:
            raw=subprocess.check_output(args,input=json.dumps(payload),text=True,stderr=subprocess.DEVNULL,timeout=360)
            return json.loads(raw)
        except Exception:
            return {"error":"Test result not confirmed; review carrier and attempt history before any further call.","live_enabled":False}
