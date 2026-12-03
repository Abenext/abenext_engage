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
from abenext_engage.telephone_test_job_policy import root,exclusive,available,verify

def snapshot(agent):
    c,a=route(agent)
    return c,a,hashlib.sha256(canonical({"agent":agent,"carrier":c,"ai":a})).hexdigest()

def enabled():
    flag=frappe.conf.get("abenext_engage_telephone_test_enabled")
    return type(flag) is int and flag==1

def arm(agent,number,direction="outgoing",seconds=60,greeting=True,confirmation=None):
    """Local CLI only; encrypted exact plan and 15-minute one-shot permission."""
    require_admin()
    if not enabled() or confirmation!="AUTHORIZE_ONE_TEST_WITH_CHARGES_AND_ENGLISH_CONSENT":raise PermissionError("Explicit operator test approval required")
    from abenext_engage.live_admission import stopped
    from abenext_engage.provider_credentials import store_cipher
    from frappe.utils.password import encrypt
    import time
    private=private_dir()
    with attempt_lock(private):
        if stopped(private):raise PermissionError("Operator stop active")
        p=root(private,True)
        if not available(p):raise PermissionError("Prior test must be reconciled")
        c,a,digest=snapshot(agent)
        plan=validate({"number":number,"direction":direction,"seconds":seconds,"greeting":greeting,"recording":False,"transcript":False,"summary":False,"artifact_consent":False},c["calling_number"])
        store_cipher(p/"approval.enc",encrypt(json.dumps({"agent":agent,"plan":plan,"fingerprint":digest,"expires":time.time()+900},separators=(",",":"))))
    return {"armed":True,"direction":direction,"seconds":seconds,"live_enabled":False}

def approval(p):
    from frappe.utils.password import decrypt
    from abenext_engage.provider_credentials import read_cipher
    return json.loads(decrypt(read_cipher(p/"approval.enc")))

def execute(private,site,payload):
    script=Path(frappe.get_app_path("abenext_engage")).parent/"media/telephone_test_run.py"
    args=[str(private/"engage-e1-venv/bin/python"),str(script),"--private",str(private),"--site",site,"--run-authorized-test"]
    try:
        return json.loads(subprocess.check_output(args,input=json.dumps(payload),text=True,stderr=subprocess.DEVNULL,timeout=360))
    except Exception:
        return {"error":"Test result not confirmed; review carrier before any further call.","live_enabled":False}


def agents():
    require_admin()
    return [{"name":r.name,"agent_name":r.agent_name,"language":r.language} for r in frappe.get_all("ABX Engage Agent",filters={"status":"Draft"},fields=["name","agent_name","language"],limit_page_length=100)]

def run(agent,number,confirmation=None,seconds=60,mode="probe"):
    require_admin()
    if mode!="probe" or confirmation!="CHECK_TEST_PROXY_AND_PROVIDER":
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
        try:
            raw=subprocess.check_output(args,input=json.dumps(payload),text=True,stderr=subprocess.DEVNULL,timeout=360)
            return json.loads(raw)
        except Exception:
            return {"error":"Test result not confirmed; review carrier and attempt history before any further call.","live_enabled":False}

def archive_completed(confirmation=None):
    """Archive only a finished, independently reconciled test; never clear uncertainty."""
    require_admin()
    if confirmation!="ARCHIVE_RECONCILED_TELEPHONE_TEST":raise PermissionError("Explicit review required")
    from abenext_engage.provider_credentials import read_cipher
    from abenext_engage.live_call_ledger import Ledger,TERMINAL
    import os
    import secrets
    private=private_dir()
    with attempt_lock(private):
        p=root(private)
        result=json.loads(read_cipher(p/"result.json"))
        if result.get("uncertain") or result.get("carrier_termination_confirmed") is not True:
            raise PermissionError("Carrier outcome needs separate reconciliation")
        ledger=Ledger(p)
        rows=ledger.history()
        if len(rows)!=1 or rows[0]["state"]!="terminal" or rows[0]["terminal"] not in TERMINAL:
            raise PermissionError("Terminal attempt evidence required")
        name="engage-telephone-test-archive-"+secrets.token_hex(12)
        os.rename(p,private/name)
        fd=os.open(private,os.O_DIRECTORY|os.O_RDONLY)
        try:os.fsync(fd)
        finally:os.close(fd)
    return {"archived":True,"live_enabled":False}
