"""Administrator-only encrypted transfer configuration draft; no runtime use."""
import json
import secrets
import frappe
from abenext_engage.agent_api import require_admin
from abenext_engage.agent_policy import valid_id
from abenext_engage.provider_credentials import private_dir,read_cipher,store_cipher
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.gemini_setup import protected_post
from abenext_engage.transfer_draft_policy import defaults,validate

def path(agent):
    if not valid_id(agent):
        raise ValueError("Invalid agent")
    return private_dir()/("engage-transfer-draft-"+agent+".enc")

def read(agent):
    from frappe.utils.password import decrypt
    try:
        item=json.loads(decrypt(read_cipher(path(agent))))
    except FileNotFoundError:
        return {"revision":"","settings":defaults()}
    if not isinstance(item,dict) or set(item)!={"revision","settings"} or not isinstance(item["revision"],str) or len(item["revision"])!=32:
        raise ValueError("Invalid saved draft")
    return {"revision":item["revision"],"settings":validate(item["settings"])}

def check_agent(agent):
    from abenext_engage.common_voice_api import selected
    path(agent)
    selected(agent)

@frappe.whitelist(methods=["GET"])
def status(agent):
    require_admin()
    try:
        check_agent(agent)
        return {"available":True,"runtime_enabled":False,**read(agent)}
    except Exception:
        return {"available":False,"runtime_enabled":False,"reason":"Saved agent or draft unavailable."}

@frappe.whitelist(methods=["POST"])
def save(agent,settings,revision="",confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="SAVE_TRANSFER_CONFIGURATION_DRAFT":
        frappe.throw("Protected configuration authorization required",frappe.PermissionError)
    try:
        from frappe.utils.password import encrypt
        values=validate(json.loads(settings) if isinstance(settings,str) else settings)
        with attempt_lock(private_dir()):
            check_agent(agent)
            if read(agent)["revision"]!=revision:
                raise ValueError("Stale draft")
            item={"revision":secrets.token_hex(16),"settings":values}
            cipher=encrypt(json.dumps(item,separators=(",",":"),ensure_ascii=False))
            if len(cipher)>4096:
                raise ValueError("Configuration size limit")
            store_cipher(path(agent),cipher)
            if read(agent)!=item:
                raise ValueError("Read-back failed")
        return {"saved":True,"available":True,"runtime_enabled":False,**item}
    except Exception:
        return {"saved":False,"runtime_enabled":False,"reason":"Draft not confirmed. Check destinations, limits and revision; reload before retrying."}
