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

PAIR=("Anthropic Claude","ElevenLabs","Ollama","Custom AI Provider")

def pair_configuration(language,provider):
    from abenext_engage.ai_profile_api import load as load_profile,gate
    from abenext_engage.speech_pair_policy import validate_pair
    gate()
    speech=load_profile("ElevenLabs")
    if provider in ("Ollama","Custom AI Provider"):
        from abenext_engage.local_gateway_policy import validate_gateway
        from abenext_engage.speech_pair_policy import validate_speech
        approved=frappe.conf.get("abenext_engage_local_ai_gateways") or {}
        gateway=validate_gateway(provider,load_profile(provider),approved)
        return {**validate_speech(speech,language),**gateway}
    return validate_pair(load_profile("Anthropic Claude"),speech,language)

@frappe.whitelist(methods=["GET"])
def capability(agent):
    doc,settings=selected(agent)
    if settings["ai_provider"]=="Azure OpenAI":
        from abenext_engage.ai_profile_api import load as load_profile
        from abenext_engage.azure_realtime_policy import connection
        try:
            profile=load_profile("Azure OpenAI")
            connection(profile["endpoint"],settings["ai_model"],settings["ai_voice"],profile["key"])
        except Exception:
            return {"ready":False,"reason":"Azure requires a valid resource HTTPS endpoint, Realtime deployment and supported voice."}
    if settings["ai_provider"]=="Deepgram":
        from abenext_engage.deepgram_turn_policy import validate_configuration
        try:
            validate_configuration(settings["ai_model"],settings["ai_voice"],doc.language)
        except ValueError:
            return {"ready":False,"reason":"Deepgram preview requires English, a supported managed OpenAI model and an English Aura-2 voice."}
    if settings["ai_provider"] in PAIR:
        try:
            pair_configuration(doc.language,settings["ai_provider"])
        except Exception:
            return {"ready":False,"reason":"English preview requires ElevenLabs speech configuration and the selected text provider profile. Local gateways require site-operator approval."}
    ready=site_enabled() and settings["ai_provider"] in ("Google Gemini","OpenAI","Azure OpenAI","Deepgram",*PAIR) and runtime().is_file()
    return {"ready":ready,"reason":"Selected provider microphone turn available; consent required." if ready else "Provider microphone adapter, runtime or site authorization unavailable."}

@frappe.whitelist(methods=["POST"])
def send(agent,audio,confirmation=None):
    doc,settings=selected(agent)
    if not site_enabled() or not protected_post() or confirmation!="AUTHORIZE_MICROPHONE_TURN":
        frappe.throw("Protected microphone authorization required",frappe.PermissionError)
    if settings["ai_provider"] not in ("Google Gemini","OpenAI","Azure OpenAI","Deepgram",*PAIR):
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
            root=Path(frappe.get_app_path("abenext_engage")).parent/"media"
            provider=settings["ai_provider"]
            if provider=="Google Gemini":
                script=root/"gemini_voice_turn.py"
                key=load()
            elif provider in PAIR:
                script=root/"speech_pair_turn.py"
                pair=pair_configuration(doc.language)
                key=""
            else:
                from abenext_engage.ai_profile_api import load as load_profile
                script=root/("deepgram_voice_turn.py" if provider=="Deepgram" else "openai_voice_turn.py")
                profile=load_profile(provider)
                key=profile["key"]
            payload={"key":key,"model":settings["ai_model"],"voice":settings["ai_voice"],"language":str(doc.language)[:40],"greeting":str(doc.greeting or "")[:2000],"instructions":str(doc.instructions or "")[:6000],"audio":audio}
            if provider in PAIR:
                payload.update(pair)
            if provider=="Azure OpenAI":
                payload.update({"provider":provider,"endpoint":profile["endpoint"]})
            if provider=="Deepgram":
                from abenext_engage.deepgram_turn_policy import validate_configuration
                validate_configuration(payload["model"],payload["voice"],payload["language"])
            store_cipher(cooldown_path(),str(time.time()))
            result=subprocess.run([str(runtime()),str(script)],input=json.dumps(payload),text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=40,check=True)
            data=json.loads(result.stdout)
            from abenext_engage.voice_preview_policy import check_output
            if data.get("verified") is not True:
                raise ValueError("Unconfirmed response")
            check_output({"verified":True,"turns":[data["audio"],data["audio"]]})
            return {"verified":True,"audio":data["audio"],"input_text":str(data.get("input_text",""))[:4000],"output_text":str(data.get("output_text",""))[:4000]}
    except Exception:
        return {"verified":False,"reason":"Microphone turn not confirmed. Check provider charges and configuration before retrying."}
