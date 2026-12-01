"""Administrator-only channel draft setup and offline routing, no external delivery."""
import hashlib
import json
import frappe
from abenext_engage.e4_api import require_schema,KNOW
from abenext_engage.agent_api import DT as AGENT
from abenext_engage.chat_test_api import site_chat_enabled
from abenext_engage.install_setup import status as encryption_status
from abenext_engage.provider_credentials import private_dir,read_cipher,store_cipher
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.gemini_setup import protected_post
from abenext_engage.chat_channel_policy import CHANNELS,validate,public
from abenext_engage.e4_policy import reply
from abenext_engage.e2_policy import text_value

def enabled():
    return site_chat_enabled() and encryption_status()["encryption_key_format_valid"]

def gate():
    require_schema()
    if not enabled():
        frappe.throw("Secure site chat preview authorization required",frappe.PermissionError)

def path_for(channel):
    if channel not in CHANNELS:
        raise ValueError("Unknown channel")
    return private_dir()/("engage-chat-channel-"+channel+".enc")

def load(channel):
    from frappe.utils.password import decrypt
    cipher=read_cipher(path_for(channel))
    data=json.loads(decrypt(cipher))
    if data.get("channel")!=channel:
        raise ValueError("Channel mismatch")
    checked=validate(channel,{key:data[key] for key in ("label","agent","source","account","token","secret","verify_token")})
    return checked,hashlib.sha256(cipher.encode()).hexdigest()

def links(data):
    agent=frappe.db.get_value(AGENT,data["agent"],["agent_name","ai_provider","language","status"],as_dict=True)
    source=frappe.db.get_value(KNOW,data["source"],["name","title","source_type","question","content","status","language","modified"],as_dict=True)
    if not agent or agent.status!="Draft" or not agent.ai_provider or not source or source.status!="Ready for Preview":
        raise ValueError("Saved AI agent and reviewed source required")
    if agent.language!="English + Urdu" and source.language not in (agent.language,"English + Urdu"):
        raise ValueError("Knowledge language must match agent")
    return agent,source

@frappe.whitelist(methods=["GET"])
def capability():
    require_schema()
    state={"enabled":enabled(),"channels":[{"id":key,"label":label} for key,label in CHANNELS.items()],"live_enabled":False,"agents":[],"sources":[]}
    if state["enabled"]:
        state["agents"]=[dict(r) for r in frappe.get_all(AGENT,filters={"status":"Draft","ai_provider":["!=",""]},fields=["name","agent_name","ai_provider","language"],order_by="modified desc, name asc",limit_page_length=100)]
        state["sources"]=[dict(r) for r in frappe.get_all(KNOW,filters={"status":"Ready for Preview"},fields=["name","title","language"],order_by="modified desc, name asc",limit_page_length=100)]
    return state

@frappe.whitelist(methods=["GET"])
def status(channel):
    gate()
    try:
        data,revision=load(channel)
    except FileNotFoundError:
        return {"configured":False,"revision":"","live_enabled":False}
    except Exception:
        return {"configured":False,"unavailable":True,"live_enabled":False}
    try:
        links(data)
        route_ready=True
    except Exception:
        route_ready=False
    return {"configured":True,"profile":public(data),"revision":revision,"route_ready":route_ready,"live_enabled":False}

@frappe.whitelist(methods=["POST"])
def configure(channel,values,expected_revision="",confirmation=None):
    gate()
    if not protected_post() or confirmation!="AUTHORIZE_CHAT_CHANNEL_SETUP":
        frappe.throw("Protected channel setup authorization required",frappe.PermissionError)
    from frappe.utils.password import encrypt
    try:
        with attempt_lock(private_dir()):
            try:
                previous,revision=load(channel)
            except FileNotFoundError:
                previous,revision=None,""
            if expected_revision!=revision:
                return {"saved":False,"reason":"Configuration changed. Reload before editing."}
            data=validate(channel,values,previous)
            links(data)
            cipher=encrypt(json.dumps(data,separators=(",",":"),ensure_ascii=False))
            if len(cipher)>4096:
                raise ValueError("Credential size exceeds storage limit")
            store_cipher(path_for(channel),cipher)
            saved,revision=load(channel)
            if saved!=data:
                raise ValueError("Read-back mismatch")
            return {"saved":True,"configured":True,"profile":public(saved),"revision":revision,"route_ready":True,"live_enabled":False}
    except Exception:
        return {"saved":False,"reason":"Channel configuration not confirmed. Check account, credentials, agent, source and site encryption."}

@frappe.whitelist(methods=["POST"])
def clear(channel,expected_revision,confirmation=None):
    gate()
    if not protected_post() or confirmation!="REMOVE_CHAT_CHANNEL_SETUP":
        frappe.throw("Protected channel removal authorization required",frappe.PermissionError)
    with attempt_lock(private_dir()):
        data,revision=load(channel)
        if revision!=expected_revision:
            return {"removed":False,"reason":"Configuration changed. Reload first."}
        path_for(channel).unlink()
    return {"removed":True,"live_enabled":False}

@frappe.whitelist(methods=["POST"])
def preview(channel,question,expected_revision,confirmation=None):
    gate()
    if not protected_post() or confirmation!="TEST_OFFLINE_CHAT_ROUTE":
        frappe.throw("Explicit offline test authorization required",frappe.PermissionError)
    try:
        with attempt_lock(private_dir()):
            data,revision=load(channel)
            if revision!=expected_revision:
                raise ValueError("Configuration changed")
            agent,source=links(data)
            result=reply(text_value(question,500,True),agent.language,[source])
            return {"tested":True,"agent":agent.agent_name,"ai_provider":agent.ai_provider,"answer":result["answer"],"match_status":result["match_status"],"external_dispatches":0,"ai_generated":False,"live_enabled":False}
    except Exception:
        return {"tested":False,"reason":"Saved route unavailable. Reload and check the selected agent and source."}
