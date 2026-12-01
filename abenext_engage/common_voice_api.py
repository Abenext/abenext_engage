"""Isolated one-shot selected-agent synthetic voice playback. No telephone actions."""
import json
import subprocess
from pathlib import Path
import frappe
from abenext_engage.agent_api import require_admin, DT
from abenext_engage.agent_policy import valid_id
from abenext_engage.agent_ai import resolve
from abenext_engage.provider_credentials import private_dir, enabled
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.voice_preview_api import audio_enabled, is_armed, arm_path
from abenext_engage.voice_preview_policy import check_output
from abenext_engage.ai_policy import validate_settings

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
    if not enabled() or not audio_enabled():
        return {"ready":False,"reason":"Audio testing requires an authorized isolated Frappe-only site."}
    python=private_dir()/"engage-e1-venv/bin/python"
    if not python.is_file():
        return {"ready":False,"reason":"Private audio runtime unavailable."}
    if not is_armed():
        return {"ready":False,"reason":"Operator must authorize one audio test."}
    return {"ready":True,"reason":provider+" — one fictional audio test authorized."}

@frappe.whitelist(methods=["POST"])
def run(agent,confirmation=None):
    require_admin()
    if confirmation!="AUTHORIZE_AGENT_VOICE_TEST" or not enabled() or not audio_enabled():
        frappe.throw("Isolated audio authorization required",frappe.PermissionError)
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
            if not is_armed():
                return {"verified":False,"reason":"Operator authorization required"}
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
            arm_path().unlink()
            result=subprocess.run([str(python),str(script)],input=json.dumps(payload),text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=40,check=True)
            turns=check_output(json.loads(result.stdout))
        return {"verified":True,"audio":turns[0],"provider":provider}
    except Exception:
        return {"verified":False,"reason":"Voice test not confirmed. Check model access, runtime and provider charges before rearming."}
