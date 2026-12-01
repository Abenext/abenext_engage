"""Administrator-only bounded microphone preview. No persisted audio or transcript."""
import base64
import json
import subprocess
import time
from pathlib import Path
import frappe
from abenext_engage.common_voice_api import selected, site_enabled, runtime, cooldown_ready, cooldown_path
from abenext_engage.gemini_setup import protected_post, load
from abenext_engage.provider_credentials import private_dir, store_cipher
from abenext_engage.e1_policy import attempt_lock

@frappe.whitelist(methods=["GET"])
def capability(agent):
    doc,settings=selected(agent)
    ready=site_enabled() and settings["ai_provider"]=="Google Gemini" and runtime().is_file()
    return {"ready":ready,"reason":"Gemini microphone turn available; consent required." if ready else "Gemini runtime or site authorization unavailable."}

@frappe.whitelist(methods=["POST"])
def send(agent,audio,confirmation=None):
    doc,settings=selected(agent)
    if not site_enabled() or not protected_post() or confirmation!="AUTHORIZE_MICROPHONE_TURN":
        frappe.throw("Protected microphone authorization required",frappe.PermissionError)
    if settings["ai_provider"]!="Google Gemini":
        return {"verified":False,"reason":"Provider microphone adapter unavailable"}
    try:
        if not isinstance(audio,str) or len(audio)>341336:
            raise ValueError("Input limit")
        pcm=base64.b64decode(audio,validate=True)
        if not 3200<=len(pcm)<=256000 or len(pcm)%2:
            raise ValueError("Invalid PCM")
        with attempt_lock(private_dir()):
            if not cooldown_ready():
                return {"verified":False,"reason":"Site voice cooldown active. Retry after 60 seconds."}
            script=Path(frappe.get_app_path("abenext_engage")).parent/"media/gemini_voice_turn.py"
            payload={"key":load(),"model":settings["ai_model"],"voice":settings["ai_voice"],"language":str(doc.language)[:40],"greeting":str(doc.greeting or "")[:2000],"instructions":str(doc.instructions or "")[:6000],"audio":audio}
            store_cipher(cooldown_path(),str(time.time()))
            result=subprocess.run([str(runtime()),str(script)],input=json.dumps(payload),text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=40,check=True)
            data=json.loads(result.stdout)
            if data.get("verified") is not True or len(data.get("audio",""))>970000:
                raise ValueError("Unconfirmed response")
            return {"verified":True,"audio":data["audio"],"input_text":str(data.get("input_text",""))[:4000],"output_text":str(data.get("output_text",""))[:4000]}
    except Exception:
        return {"verified":False,"reason":"Microphone turn not confirmed. Check provider charges and configuration before retrying."}
