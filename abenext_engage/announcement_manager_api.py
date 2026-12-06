"""Administrator-only drafts and isolated, explicitly authorized review tools."""
import json
import secrets
import frappe
from abenext_engage.agent_api import require_admin
from abenext_engage.agent_policy import valid_id
from abenext_engage.provider_credentials import private_dir
from abenext_engage.announcement_draft_storage import read_cipher,store_cipher
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.gemini_setup import protected_post
from abenext_engage.transfer_draft_api import check_agent
from abenext_engage.announcement_manager_policy import defaults,validate

def path(agent):
    if not valid_id(agent):raise ValueError("Invalid agent")
    return private_dir()/("engage-announcement-draft-"+agent+".enc")

def read(agent):
    from frappe.utils.password import decrypt
    try:
        item=json.loads(decrypt(read_cipher(path(agent))))
    except FileNotFoundError:
        return {"revision":"","settings":defaults()}
    if not isinstance(item,dict) or set(item)!={"revision","settings"} or not isinstance(item["revision"],str) or len(item["revision"])!=32:
        raise ValueError("Invalid saved draft")
    return {"revision":item["revision"],"settings":validate(item["settings"])}

@frappe.whitelist(methods=["GET"])
def status(agent):
    require_admin()
    try:
        check_agent(agent)
        return {"available":True,"live_enabled":False,**read(agent)}
    except Exception:
        return {"available":False,"live_enabled":False,"reason":"Saved agent or announcement draft unavailable."}

@frappe.whitelist(methods=["POST"])
def save(agent,settings,revision="",confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="SAVE_ANNOUNCEMENT_DRAFT":
        frappe.throw("Protected configuration authorization required",frappe.PermissionError)
    try:
        from frappe.utils.password import encrypt
        values=validate(json.loads(settings) if isinstance(settings,str) else settings)
        with attempt_lock(private_dir()):
            check_agent(agent)
            if read(agent)["revision"]!=revision:raise ValueError("Stale draft")
            item={"revision":secrets.token_hex(16),"settings":values}
            cipher=encrypt(json.dumps(item,separators=(",",":"),ensure_ascii=False))
            if len(cipher)>16384:raise ValueError("Configuration size limit")
            store_cipher(path(agent),cipher)
            if read(agent)!=item:raise ValueError("Read-back failed")
        return {"saved":True,"available":True,"live_enabled":False,**item}
    except Exception:
        return {"saved":False,"live_enabled":False,"reason":"Draft not confirmed. Reload and check locale and scripts."}

def review_draft(agent,revision,role):
    from abenext_engage.announcement_manager_policy import ROLES
    check_agent(agent)
    item=read(agent)
    if not revision or item["revision"]!=revision or role not in ROLES:
        raise ValueError("Save and reload the exact announcement draft first")
    return item["settings"]

@frappe.whitelist(methods=["POST"])
def detect_language(agent,revision,role,confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="DETECT_SAVED_REVIEW_LANGUAGE":
        frappe.throw("Protected review request required",frappe.PermissionError)
    import subprocess
    from pathlib import Path
    try:
        private=private_dir()
        python=private/"engage-language-venv/bin/python"
        root=Path(frappe.get_app_path("abenext_engage")).parent
        if not python.is_file():return {"state":"unavailable","language":None}
        with attempt_lock(private):
            settings=review_draft(agent,revision,role)
            result=subprocess.run([str(python),"-m","abenext_engage.language_detection"],
                cwd=root,input=json.dumps(settings["scripts"][role]),text=True,
                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20,check=True)
            value=json.loads(result.stdout)
            import re
            language=value.get("language")
            state=value.get("state")
            if state=="detected" and isinstance(language,str) and re.fullmatch(r"[a-z]{2}",language):
                return {"state":"detected","language":language,
                        "matches_locale":settings["locale"].split("-")[0]==language}
            return {"state":"uncertain" if state=="uncertain" else "unavailable","language":None}
    except Exception:
        return {"state":"unavailable","language":None}

@frappe.whitelist(methods=["POST"])
def generate_voice(agent,revision,role,confirmation=None):
    require_admin()
    from abenext_engage.provider_credentials import gate
    gate()
    if not protected_post() or confirmation!="GENERATE_ONE_REVIEW_WAV_AND_AUTHORIZE_CHARGES":
        frappe.throw("Explicit isolated speech budget authorization required",frappe.PermissionError)
    import base64
    from abenext_engage.announcement_speech_credentials import load_provider
    from abenext_engage.announcement_multi_speech import generate
    try:
        with attempt_lock(private_dir()):
            settings=review_draft(agent,revision,role)
            result=generate(settings,role,load_provider(settings["provider"]))
            # Never install, approve or change live audio from this endpoint.
            if review_draft(agent,revision,role)!=settings:
                raise ValueError("Draft changed during review")
        return {"generated":True,"sha256":result["sha256"],"seconds":result["seconds"],
                "audio_b64":base64.b64encode(result["audio"]).decode("ascii"),
                "approved":False,"live_enabled":False}
    except Exception:
        return {"generated":False,"reason":"Review generation not confirmed. Check saved speech provider configuration, voice and isolated provider access; reconcile charges before retrying."}
