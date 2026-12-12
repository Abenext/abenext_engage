"""Isolated AI chat with one operator arm per external generation."""
import json
import os
import subprocess
import time
from pathlib import Path
import frappe
from abenext_engage.e4_api import require_schema,KNOW,CONV,KF,CF,row
from abenext_engage.ai_api import public_settings,DT as AI_DT
from abenext_engage.ai_credentials import status as key_status,key_path
from abenext_engage.provider_credentials import enabled,gate,private_dir,read_cipher
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.ai_policy import validate_key
from abenext_engage.agent_policy import valid_id
from abenext_engage.usage_policy import token_pair
from abenext_engage.chat_test_policy import prepare,answer_text,MODE,CONFIRM,ARM,MAX_TURNS

EXTRA=["ai_model","turn_number"]


def permitted():
    flag=frappe.conf.get("abenext_engage_chat_test")
    return enabled() and type(flag) is int and flag==1


def arm_path():
    return private_dir()/"engage-chat-test.arm"


def armed():
    try:
        expiry=int(read_cipher(arm_path()))
        return time.time()<expiry<=time.time()+600
    except (OSError,ValueError):
        return False


def arm(confirmation=None):
    gate()
    if not permitted() or confirmation!=ARM:
        raise RuntimeError("Explicit isolated chat authorization required")
    with attempt_lock(private_dir()):
        fd=os.open(arm_path(),os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"w") as stream:
            stream.write(str(int(time.time())+600))
            stream.flush()
            os.fsync(stream.fileno())
    return {"armed":True,"expires_in_seconds":600}


def disarm(confirmation=None):
    gate()
    if confirmation!="DISARM_FICTIONAL_AI_CHAT":
        raise RuntimeError("Explicit disarm required")
    with attempt_lock(private_dir()):
        try:
            read_cipher(arm_path())
            arm_path().unlink()
        except FileNotFoundError:
            pass
    return {"armed":False}


@frappe.whitelist(methods=["GET"])
def capability():
    require_schema()
    isolated=permitted()
    agents=selected_agents() if site_chat_enabled() else []
    if not isolated and not agents:
        return {"enabled":False,"ready":False,"sources":[],"agents":[]}
    sources=frappe.get_all(KNOW,filters={"status":["in",["Ready","Ready for Preview"]]},fields=["name","title","language"],
                           order_by="modified desc, name asc",limit_page_length=101)
    return {"enabled":True,"ready":isolated and armed() and key_status()["configured"],"isolated":isolated,"agents":agents,"sources":[dict(r) for r in sources[:100]],
            "truncated":len(sources)>100}


@frappe.whitelist(methods=["POST"])
def ask(session_label,language,question,source_id,confirmation=None):
    require_schema()
    gate()
    if not permitted() or confirmation!=CONFIRM:
        frappe.throw("Explicit isolated fictional chat authorization required",frappe.PermissionError)
    if not valid_id(source_id):
        frappe.throw("Invalid source")
    private=private_dir()
    python=private/"engage-e1-venv/bin/python"
    script=Path(frappe.get_app_path("abenext_engage")).parent/"media/chat_test.py"
    if not python.is_file() or not script.is_file() or not frappe.conf.get("encryption_key"):
        return {"verified":False,"reason":"Private runtime or key unavailable"}
    from frappe.utils.password import decrypt
    with attempt_lock(private):
        if not armed():
            return {"verified":False,"reason":"Operator must arm this request"}
        source=frappe.db.get_value(KNOW,source_id,KF,as_dict=True)
        if not source:
            frappe.throw("Source unavailable")
        settings=public_settings(frappe.get_single(AI_DT))
        history=frappe.get_all(CONV,filters={"session_label":session_label,"mode":MODE},
                               fields=CF+EXTRA,order_by="turn_number asc, name asc",limit_page_length=MAX_TURNS)
        try:
            payload=prepare(session_label,language,question,source,history,settings["realtime_model"])
            key=validate_key(decrypt(read_cipher(key_path())))
        except Exception:
            return {"verified":False,"reason":"Source, session or credential validation failed"}
        arm_path().unlink()
        try:
            from abenext_engage.engage_license_api import licensed_provider_call, confirmed_ai_process
            result=licensed_provider_call("engage.chat_preview",["isolated-chat",session_label,len(history)+1],str(source_id),payload,lambda:subprocess.run([str(python),str(script)],input=json.dumps({"key":key,"payload":payload}),
                    text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=35,check=True),confirmed=confirmed_ai_process)
            data=json.loads(result.stdout)
            if data.get("verified") is not True:
                raise ValueError("Unconfirmed")
            answer=answer_text(data["answer"])
            doc=frappe.get_doc({"doctype":CONV,"session_label":session_label,"language":language,"question":payload["question"],
                 "answer":answer,"match_status":"AI assisted","knowledge_source":source_id,"source_title":source.title,
                 "source_modified":str(source.modified),"mode":MODE,"ai_model":payload["model"],"turn_number":len(history)+1,
                 "usage_json":json.dumps(token_pair(data.get("usage")))})
            doc.flags.engage_ai_exchange=True
            doc.insert(ignore_permissions=True)
            # Persist before releasing shared lock. No automatic retry if result uncertain.
            frappe.db.commit()
        except Exception:
            frappe.db.rollback()
            return {"verified":False,"reason":"Result not confirmed; inspect history and provider charges before rearming"}
    return {"verified":True,"exchange":row(doc,CF+EXTRA),"grounding_verified":False}


SELECTED_PROVIDERS=("Google Gemini","OpenAI","Anthropic Claude","Ollama","Custom AI Provider")

def site_chat_enabled():
    from abenext_engage.common_voice_api import site_enabled
    flag=frappe.conf.get("abenext_engage_site_chat_preview")
    return site_enabled() and type(flag) is int and flag==1

def selected_profile(agent):
    from abenext_engage.common_voice_api import selected
    from abenext_engage.ai_profile_api import load,gate as profile_gate
    from abenext_engage.selected_chat_policy import profile_payload
    doc,settings=selected(agent)
    provider=settings["ai_provider"]
    if provider not in SELECTED_PROVIDERS:
        raise ValueError("Selected provider text adapter unavailable")
    if provider=="Google Gemini":
        from abenext_engage.gemini_setup import gate as gemini_gate,load as gemini_key
        from abenext_engage.gemini_review_policy import review_model,MODELS
        gemini_gate()
        model=review_model(frappe.conf.get("abenext_engage_gemini_review_model") or MODELS[0])
        return doc,{"provider":provider,"model":model,"key":gemini_key()}
    profile_gate()
    profile=load(provider)
    return doc,profile_payload(provider,profile,frappe.conf.get("abenext_engage_local_ai_gateways") or {})

def selected_agents():
    from abenext_engage.agent_api import DT
    rows=frappe.get_all(DT,filters={"status":"Draft","ai_provider":["in",SELECTED_PROVIDERS]},fields=["name","agent_name","ai_provider","language"],order_by="modified desc",limit_page_length=100)
    result=[]
    for item in rows:
        try:
            doc,config=selected_profile(item.name)
            result.append(dict(item))
        except Exception:
            continue
    return result

@frappe.whitelist(methods=["POST"])
def ask_selected(agent,session_label,language,question,source_id,confirmation=None):
    require_schema()
    from abenext_engage.gemini_setup import protected_post
    from abenext_engage.common_voice_api import runtime,cooldown_ready,cooldown_path
    from abenext_engage.provider_credentials import store_cipher
    from abenext_engage.chat_test_policy import prepare_selected
    from abenext_engage.selected_chat_policy import bound_session
    if not site_chat_enabled() or not protected_post() or confirmation!="AUTHORIZE_SELECTED_AGENT_CHAT":
        frappe.throw("Protected fictional chat authorization required",frappe.PermissionError)
    public_mode={"__general__":"general","__web__":"web"}.get(source_id) if isinstance(source_id,str) else None
    if (not public_mode and not valid_id(source_id)) or not valid_id(agent):
        frappe.throw("Select a saved agent and reviewed source")
    with attempt_lock(private_dir()):
        if not cooldown_ready():
            return {"verified":False,"reason":"Site preview cooldown active; wait 60 seconds before another request."}
        try:
            doc,config=selected_profile(agent)
            if language!=doc.language:
                raise ValueError("Use selected agent language")
            if public_mode and config["provider"]!="Google Gemini":
                raise ValueError("Public knowledge currently requires the Gemini adapter")
            source=None if public_mode else frappe.db.get_value(KNOW,source_id,KF,as_dict=True)
            if not public_mode and not source:raise ValueError("Source unavailable")
            label=bound_session(session_label,agent,config["provider"],config["model"],str(doc.modified))
            history=frappe.get_all(CONV,filters={"session_label":label,"mode":MODE},fields=CF+EXTRA,order_by="turn_number asc, name asc",limit_page_length=MAX_TURNS)
            payload=prepare_selected(label,language,question,source,history,config["model"],public_mode=public_mode)
            script=Path(frappe.get_app_path("abenext_engage")).parent/"media/selected_chat.py"
            if not runtime().is_file() or not script.is_file():
                raise ValueError("Private runtime unavailable")
        except Exception:
            return {"verified":False,"reason":"Agent, source, session or runtime validation failed. Start a new conversation if settings changed."}
        store_cipher(cooldown_path(),str(time.time()))
        try:
            from abenext_engage.engage_license_api import licensed_provider_call, confirmed_ai_process
            result=licensed_provider_call("engage.chat_preview",[label,len(history)+1],str(agent),{ "payload":payload,"provider":config["provider"],"instructions":"" if public_mode else str(doc.instructions or "")[:4000]},lambda: subprocess.run([str(runtime()),str(script)],input=json.dumps({"config":config,"payload":payload,"instructions":"" if public_mode else str(doc.instructions or "")[:4000]},ensure_ascii=False),text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=35,check=True),confirmed=confirmed_ai_process)
            data=json.loads(result.stdout)
            if data.get("verified") is not True:raise ValueError("Unconfirmed response")
            answer=answer_text(data["answer"])
            record=frappe.get_doc({"doctype":CONV,"session_label":label,"language":language,"question":payload["question"],"answer":answer,"match_status":"AI assisted","knowledge_source":"" if public_mode else source_id,"source_title":("Public web search" if public_mode=="web" else "General AI knowledge") if public_mode else source.title,"source_modified":"public-"+public_mode+"-v1" if public_mode else str(source.modified),"mode":MODE,"ai_model":config["model"],"turn_number":len(history)+1,"usage_json":json.dumps(token_pair(data.get("usage")))})
            record.flags.engage_ai_exchange=True
            record.insert(ignore_permissions=True)
            frappe.db.commit()
        except Exception:
            frappe.db.rollback()
            return {"verified":False,"reason":"Result not confirmed. Inspect Conversation History and provider charges before retrying."}
    return {"verified":True,"exchange":row(record,CF+EXTRA),"grounding_verified":False}
