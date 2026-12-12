"""Administrator-only selected-agent review draft; no automatic records or actions."""
import json
import os
import subprocess
from pathlib import Path
import frappe
from abenext_engage.e2_api import require_admin
from abenext_engage.proof import test_gate,DT
from abenext_engage.gemini_setup import protected_post
from abenext_engage.provider_credentials import private_dir
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.agent_policy import valid_id
from abenext_engage.call_artifacts import exact_paths,read_private_json
from abenext_engage.ai_review_policy import payload,draft

def enabled():
    flag=frappe.conf.get("abenext_engage_ai_review_test")
    try:
        test_gate()
    except RuntimeError:
        return False
    return type(flag) is int and flag==1

@frappe.whitelist(methods=["GET"])
def capability():
    require_admin()
    ready=enabled()
    return {"enabled":ready,"reason":"Select terminal isolated evidence and a configured text-capable agent." if ready else "AI review requires an explicitly authorized isolated test site."}

@frappe.whitelist(methods=["POST"])
def generate(call_log,agent,confirmation=None):
    require_admin()
    if not enabled() or not protected_post() or confirmation!="AUTHORIZE_ISOLATED_AI_REVIEW":
        frappe.throw("Explicit isolated AI review authorization required",frappe.PermissionError)
    if not valid_id(call_log) or not valid_id(agent):
        frappe.throw("Select saved call evidence and agent")
    from abenext_engage.chat_test_api import selected_profile
    from abenext_engage.common_voice_api import runtime,cooldown_ready,cooldown_path
    from abenext_engage.provider_credentials import store_cipher
    import time
    try:
        private=private_dir()
        with attempt_lock(private):
            test_gate()
            if frappe.db.count(DT)!=1 or frappe.db.get_value(DT,call_log,"status") not in ("Completed","Failed"):
                raise ValueError("Terminal isolated proof required")
            evidence=read_private_json(exact_paths(private,call_log)["evidence"])
            from abenext_engage.common_voice_api import selected
            doc,settings=selected(agent)
            if settings["ai_provider"]=="Google Gemini":
                from abenext_engage.gemini_setup import gate,load
                from abenext_engage.gemini_review_policy import review_model
                gate()
                model=review_model(frappe.conf.get("abenext_engage_gemini_review_model"))
                config={"provider":"Google Gemini","model":model,"key":load()}
                script=Path(frappe.get_app_path("abenext_engage")).parent/"media/gemini_review.py"
            else:
                doc,config=selected_profile(agent)
                script=Path(frappe.get_app_path("abenext_engage")).parent/"media/selected_chat.py"
            request=payload(evidence,config["model"],doc.language)
            if not runtime().is_file() or not script.is_file() or not cooldown_ready():
                raise ValueError("Runtime or cooldown unavailable")
            # Reserve one attempt per isolated call before contacting provider.
            marker=private/("engage-review-"+call_log+".attempt")
            fd=os.open(marker,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"w") as stream:
                stream.write("reserved\n")
                stream.flush()
                os.fsync(stream.fileno())
            store_cipher(cooldown_path(),str(time.time()))
            from abenext_engage.engage_license_api import licensed_provider_call, confirmed_ai_process
            result=licensed_provider_call("engage.call_review",[call_log,agent],str(agent),request,lambda: subprocess.run([str(runtime()),str(script)],input=json.dumps({"config":config,"payload":request,"instructions":"Review the fictional transcript only; no external actions."},ensure_ascii=False),text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=35,check=True),confirmed=confirmed_ai_process)
            data=json.loads(result.stdout)
            if data.get("verified") is not True:
                raise ValueError("Review unconfirmed")
            summary=draft(data["answer"])
            return {"verified":True,"summary":summary,"status":"Draft","human_review_required":True,"external_dispatches":0}
    except Exception:
        return {"verified":False,"reason":"Review not confirmed. Check test authorization, transcript retention, agent configuration and provider charges. An attempted review is not automatically retried."}
