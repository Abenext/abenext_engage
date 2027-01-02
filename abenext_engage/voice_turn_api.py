import hashlib
"""Administrator-only bounded microphone preview. No persisted audio or transcript."""
import base64
import json
import subprocess
import time
from pathlib import Path
import frappe
from abenext_engage.common_voice_api import selected, site_enabled, runtime, cooldown_ready, cooldown_path, cooldown_seconds
from abenext_engage.gemini_setup import protected_post, load
from abenext_engage.provider_credentials import private_dir, store_cipher
from abenext_engage.e1_policy import attempt_lock

PAIR=("Anthropic Claude","ElevenLabs","Ollama","Custom AI Provider")
ERRORS={
    "authentication":"Provider authentication rejected.",
    "access":"Provider account or model access rejected.",
    "model":"Provider model or endpoint unavailable.",
    "quota":"Provider rate limit or quota reached.",
    "handshake":"Provider WebSocket handshake rejected.",
    "policy":"Provider closed session with policy violation. Check model and account settings.",
    "provider_internal":"Provider reported an internal session error.",
    "connection_closed":"Provider connection closed before a complete turn.",
    "timeout":"Provider response timed out.",
    "setup_timeout":"Gemini session setup timed out.",
    "audio_response_timeout":"Gemini did not return audio after the recorded speech was submitted.",
    "completion_timeout":"Gemini returned audio but did not complete the response.",
    "network":"Provider network connection failed.",
    "configuration":"Unsupported model or voice configuration.",
    "audio_input":"Invalid microphone audio input.",
    "setup":"Provider did not confirm session setup.",
    "interrupted":"Provider interrupted the turn.",
    "audio_format":"Provider returned an unsupported audio format.",
    "output_limit":"Provider audio exceeded the preview limit.",
    "incomplete":"Provider turn was incomplete.",
    "provider_response":"Provider response not confirmed.",
    "runtime":"Private runtime or adapter execution failed.",
    "usage_authorization":"Operation authorization denied. Check Central Licensing feature entitlement, available AI units and operation reservation status.",
    "runtime_timeout":"Private audio runtime exceeded its request deadline.",
    "validation":"Microphone request or configuration validation failed."
}

def failure(code):
    code=code if isinstance(code,str) and code in ERRORS else "provider_response"
    # Fixed allowlisted text only. No raw exception, subprocess output or request payload.
    frappe.logger("abenext_engage",allow_site=True).warning("Microphone preview failure: %s",code)
    return {"verified":False,"error_code":code,"reason":ERRORS[code]+" Check provider charges before retrying.","retry_after":cooldown_seconds()}

@frappe.whitelist(methods=["GET"])
def health(agent):
    doc,settings=selected(agent)
    from abenext_engage.install_setup import runtime_health
    result=runtime_health()
    result["provider"]=settings["ai_provider"]
    result["retry_after"]=cooldown_seconds()
    return result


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
def send(agent,audio,confirmation=None,knowledge=None,history=None,context_confirmation=None):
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
                return {"verified":False,"reason":"Please wait a few seconds and try again.","retry_after":cooldown_seconds()}
            root=Path(frappe.get_app_path("abenext_engage")).parent/"media"
            provider=settings["ai_provider"]
            if provider=="Google Gemini":
                script=root/"gemini_voice_turn.py"
                key=load()
            elif provider in PAIR:
                script=root/"speech_pair_turn.py"
                pair=pair_configuration(doc.language,provider)
                key=""
            else:
                from abenext_engage.ai_profile_api import load as load_profile
                script=root/("deepgram_voice_turn.py" if provider=="Deepgram" else "openai_voice_turn.py")
                profile=load_profile(provider)
                key=profile["key"]
            payload={"key":key,"model":settings["ai_model"],"voice":settings["ai_voice"],"language":str(doc.language)[:40],"greeting":str(doc.greeting or "")[:2000],"instructions":str(doc.instructions or "")[:4000],"audio":audio}
            from abenext_engage.voice_context_policy import context_text
            source=None
            if knowledge:
                from abenext_engage.e4_api import require_schema,KNOW,KF
                from abenext_engage.agent_policy import valid_id
                require_schema()
                if not valid_id(knowledge):raise ValueError("Invalid knowledge source")
                source=frappe.db.get_value(KNOW,knowledge,KF,as_dict=True)
                if not source:raise ValueError("Knowledge source unavailable")
            payload["instructions"]=context_text(payload["instructions"],doc.language,source,history,context_confirmation)
            if provider in PAIR:
                payload.update(pair)
            if provider=="Azure OpenAI":
                payload.update({"provider":provider,"endpoint":profile["endpoint"]})
            if provider=="Deepgram":
                from abenext_engage.deepgram_turn_policy import validate_configuration
                validate_configuration(payload["model"],payload["voice"],payload["language"])
            store_cipher(cooldown_path(),str(time.time()))
            from abenext_engage.engage_license_api import licensed_provider_call, confirmed_ai_process
            result=licensed_provider_call("engage.voice_preview",[agent,hashlib.sha256(audio.encode()).hexdigest()],str(agent),{k:v for k,v in payload.items() if k in ("model","voice","language","greeting","instructions","audio","provider")},lambda: subprocess.run([str(runtime()),str(script)],input=json.dumps(payload),text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=40,check=True),confirmed=confirmed_ai_process)
            data=json.loads(result.stdout)
            from abenext_engage.voice_preview_policy import check_output
            if data.get("verified") is not True:
                return failure(data.get("error_code","provider_response"))
            check_output({"verified":True,"turns":[data["audio"],data["audio"]]})
            return {"verified":True,"audio":data["audio"],"input_text":str(data.get("input_text",""))[:4000],"output_text":str(data.get("output_text",""))[:4000],"retry_after":cooldown_seconds()}
    except subprocess.TimeoutExpired:
        return failure("runtime_timeout")
    except PermissionError:
        return failure("usage_authorization")
    except subprocess.CalledProcessError:
        return failure("runtime")
    except OSError:
        return failure("runtime")
    except ValueError:
        return failure("validation")
    except Exception:
        return failure("provider_response")

@frappe.whitelist(methods=["GET"])
def context_options(agent):
    doc,settings=selected(agent)
    from abenext_engage.e4_api import require_schema,KNOW
    require_schema()
    filters={"status":["in",["Ready","Ready for Preview"]]}
    if doc.language!="English + Urdu":
        filters["language"]=["in",[doc.language,"English + Urdu"]]
    rows=frappe.get_all(KNOW,filters=filters,fields=["name","title"],order_by="modified desc, name asc",limit_page_length=101)
    return {"sources":[dict(r) for r in rows[:100]],"truncated":len(rows)>100}

@frappe.whitelist(methods=["GET"])
def telephone_readiness(agent):
    doc,settings=selected(agent)
    from abenext_engage.telephone_contract import route
    from abenext_engage.provider_api import DT as PROVIDER_DT
    connection=doc.get("provider_connection")
    if not connection:
        return {"ready":False,"reason":"Link a saved voice provider connection in AI Agents.","live_enabled":False}
    row=frappe.db.get_value(PROVIDER_DT,connection,["name","voice_provider","connection_type","status"],as_dict=True)
    if not row:
        return {"ready":False,"reason":"Saved connection unavailable.","live_enabled":False}
    try:
        selection={"provider_connection":connection,"ai_provider":settings["ai_provider"],"status":doc.status}
        plan=route(row,selection,"inbound")
        if row["voice_provider"]=="Twilio" and row["connection_type"]=="Voice API":
            from abenext_engage.twilio_setup_api import status
        else:
            from abenext_engage.common_account_api import status
        try:
            stored=status(connection).get("configured") is True
        except Exception:
            stored=False
        gemini_linked=False
        if stored and plan["provider"]=="Twilio" and plan["family"]=="voice-api" and plan["ai_provider"]=="Google Gemini":
            try:
                from abenext_engage.gemini_setup import enabled,load
                from abenext_engage.gemini_telephone_session import setup
                if enabled():
                    load()
                    setup(settings["ai_model"],settings["ai_voice"],doc.language)
                    gemini_linked=True
            except Exception:
                pass
        return {"saved_agent_route_ready":gemini_linked,"ready":False,"provider":plan["provider"],"family":plan["family"],"ai_provider":plan["ai_provider"],"credentials_configured":stored,"remote_metadata_adapter":plan["remote_metadata_adapter"],"isolated_proof_exists":plan["isolated_proof_exists"],"reason":plan["reason"],"live_enabled":False}
    except ValueError:
        return {"ready":False,"reason":"Saved telephone route selection unavailable.","live_enabled":False}


@frappe.whitelist(methods=["POST"])
def telephone_media_test(agent,confirmation=None):
    """Selected-route synthetic RTP/SDP and loopback UDP test; no external network or calls."""
    doc,settings=selected(agent)
    if not site_enabled() or not protected_post() or confirmation!="AUTHORIZE_LOCAL_RTP_TEST":
        frappe.throw("Protected telephone media test authorization required",frappe.PermissionError)
    from abenext_engage.telephone_contract import route
    from abenext_engage.provider_api import DT as PROVIDER_DT
    from abenext_engage.rtp_media import self_test
    from abenext_engage.rtp_loopback import transport_test
    from abenext_engage.sip_local import signaling_test
    from abenext_engage.gemini_telephone_audio import self_test as gemini_audio_test
    from abenext_engage.gemini_telephone_session import self_test as gemini_session_test
    try:
        connection=doc.get("provider_connection")
        if not connection:
            raise ValueError("Select saved route")
        row=frappe.db.get_value(PROVIDER_DT,connection,["name","voice_provider","connection_type","status"],as_dict=True)
        if not row:
            raise ValueError("Missing route")
        selection={"provider_connection":connection,"ai_provider":settings["ai_provider"],"status":doc.status}
        inbound=route(row,selection,"inbound")
        outbound=route(row,selection,"outbound")
        return {"passed":True,"provider":inbound["provider"],"family":outbound["family"],"media":self_test(),"transport":transport_test(),"signaling":signaling_test(),"gemini_audio":gemini_audio_test(),"gemini_session":gemini_session_test(),"external_requests":0,"live_enabled":False}
    except Exception:
        return {"passed":False,"reason":"Select a saved linked telephone route and verify local media test readiness.","live_enabled":False}
