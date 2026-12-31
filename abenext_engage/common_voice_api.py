"""Site-authorized one-shot selected-agent synthetic voice playback. No telephone actions."""
import json
import subprocess
from pathlib import Path
import frappe
from abenext_engage.agent_api import require_admin, DT
from abenext_engage.agent_policy import valid_id
from abenext_engage.agent_ai import resolve
from abenext_engage.provider_credentials import private_dir
from abenext_engage.gemini_setup import protected_post
import time
import math
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.provider_credentials import read_cipher, store_cipher
from abenext_engage.voice_preview_policy import check_output
from abenext_engage.ai_policy import validate_settings

def site_enabled():
    flag=frappe.conf.get("abenext_engage_site_voice_preview")
    return type(flag) is int and flag==1 and frappe.session.user=="Administrator"

def runtime():
    return private_dir()/"engage-e1-venv/bin/python"

def cooldown_path():
    return private_dir()/"engage-site-voice-preview.last"

# Only stops accidental double clicks. Requests never overlap (attempt_lock) and
# each one is counted by the licence, so a long wait adds nothing.
WAIT=3

def cooldown_seconds():
    try:
        last=float(read_cipher(cooldown_path()))
        if not math.isfinite(last):
            return WAIT
        return max(0, min(WAIT, math.ceil(WAIT-(time.time()-last))))
    except FileNotFoundError:
        return 0
    except (ValueError,OSError):
        return WAIT

def cooldown_ready():
    return cooldown_seconds()==0

def selected(agent):
    require_admin()
    if not valid_id(agent):
        raise ValueError("Select a saved agent")
    doc=frappe.get_doc(DT,agent)
    if doc.status!="Draft":
        raise ValueError("Select a draft agent")
    settings=resolve(doc.get("ai_provider"))
    if not settings["ai_provider"]:
        raise ValueError("Link a saved AI configuration first")
    return doc,settings

@frappe.whitelist(methods=["GET"])
def capability(agent):
    try:
        doc,settings=selected(agent)
    except ValueError:
        return {"ready":False,"reason":"Select an agent with a saved AI configuration."}
    provider=settings["ai_provider"]
    if provider not in ("Google Gemini","OpenAI"):
        return {"ready":False,"reason":provider+" audio adapter not implemented."}
    if not site_enabled():
        return {"ready":False,"reason":"Site Administrator voice preview is not enabled."}
    python=private_dir()/"engage-e1-venv/bin/python"
    if not python.is_file():
        return {"ready":False,"reason":"Private audio runtime unavailable."}
    return {"ready":True,"reason":provider+" — ready for consent-based fictional voice playback."}

@frappe.whitelist(methods=["POST"])
def run(agent,confirmation=None):
    require_admin()
    if confirmation!="AUTHORIZE_AGENT_VOICE_TEST" or not site_enabled() or not protected_post():
        frappe.throw("Protected site audio authorization required",frappe.PermissionError)
    try:
        doc,settings=selected(agent)
        provider=settings["ai_provider"]
        if provider not in ("Google Gemini","OpenAI"):
            return {"verified":False,"reason":"Audio adapter unavailable"}
        private=private_dir()
        python=private/"engage-e1-venv/bin/python"
        root=Path(frappe.get_app_path("abenext_engage")).parent/"media"
        language="Urdu" if doc.language=="Urdu" else "English"
        with attempt_lock(private):
            if not cooldown_ready():
                return {"verified":False,"reason":"Please wait a few seconds and try again."}
            if provider=="Google Gemini":
                from abenext_engage.gemini_setup import load
                key=load()
                payload={"key":key,"model":settings["ai_model"],"voice":settings["ai_voice"],"language":language}
                script=root/"gemini_voice_preview.py"
            else:
                from abenext_engage.ai_profile_api import load
                key=load(provider)["key"]
                payload={"key":key,"settings":validate_settings({"ai_provider":"OpenAI","realtime_model":settings["ai_model"],"voice":settings["ai_voice"]}),"language":language}
                script=root/"voice_preview.py"
            if not python.is_file() or not script.is_file():
                return {"verified":False,"reason":"Private audio runtime unavailable"}
            store_cipher(cooldown_path(),str(time.time()))
            from abenext_engage.engage_license_api import licensed_provider_call, confirmed_ai_process
            result=licensed_provider_call("engage.voice_preview",[agent,str(time.time_ns())],str(agent),{k:v for k,v in payload.items() if k!="key"},lambda: subprocess.run([str(python),str(script)],input=json.dumps(payload),text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=40,check=True),confirmed=confirmed_ai_process)
            turns=check_output(json.loads(result.stdout))
        return {"verified":True,"audio":turns[0],"provider":provider}
    except Exception:
        return {"verified":False,"reason":"Voice test not confirmed. Check model access, runtime and provider charges before retrying."}
