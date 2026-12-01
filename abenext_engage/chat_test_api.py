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
    if not permitted():
        return {"enabled":False,"ready":False,"sources":[]}
    sources=frappe.get_all(KNOW,filters={"status":"Ready for Preview"},fields=["name","title","language"],
                           order_by="modified desc, name asc",limit_page_length=101)
    return {"enabled":True,"ready":armed() and key_status()["configured"],"sources":[dict(r) for r in sources[:100]],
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
            result=subprocess.run([str(python),str(script)],input=json.dumps({"key":key,"payload":payload}),
                    text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=35,check=True)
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
