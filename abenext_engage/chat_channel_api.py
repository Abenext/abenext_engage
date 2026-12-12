"""Messaging channel configuration and routing."""
import hashlib
import json
import frappe
from abenext_engage.e4_api import require_schema,KNOW
from abenext_engage.agent_api import DT as AGENT
from abenext_engage.install_setup import status as encryption_status
from abenext_engage.provider_credentials import private_dir,read_cipher,store_cipher
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.gemini_setup import protected_post
from abenext_engage.chat_channel_policy import CHANNELS,validate,public
from abenext_engage.e4_policy import reply,reviewed_source
from abenext_engage.e2_policy import text_value

def enabled():
    return encryption_status()["encryption_key_format_valid"]

def gate():
    require_schema()
    if not enabled():
        frappe.throw("Secure messaging channel configuration unavailable",frappe.PermissionError)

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
    if not agent or agent.status!="Draft" or not agent.ai_provider or not source or not reviewed_source(source,agent.language):
        raise ValueError("Saved AI agent and reviewed source required")
    return agent,source

@frappe.whitelist(methods=["GET"])
def capability():
    require_schema()
    state={"enabled":enabled(),"channels":[{"id":key,"label":label} for key,label in CHANNELS.items()],"live_enabled":False,"parallel_ai_preview":parallel_enabled(),"test_send_channels":test_send_channels(),"agents":[],"sources":[],"setups":[]}
    if state["enabled"]:
        state["agents"]=[dict(r) for r in frappe.get_all(AGENT,filters={"status":"Draft","ai_provider":["!=",""]},fields=["name","agent_name","ai_provider","language"],order_by="modified desc, name asc",limit_page_length=100)]
        state["sources"]=[dict(r) for r in frappe.get_all(KNOW,filters={"status":["in",["Ready","Ready for Preview"]]},fields=["name","title","language"],order_by="modified desc, name asc",limit_page_length=100)]
        for channel,label in CHANNELS.items():
            try:
                data,revision=load(channel)
                try:
                    links(data)
                    route_ready=True
                except Exception:
                    route_ready=False
                state["setups"].append({"channel":channel,"channel_label":label,"profile":public(data),"revision":revision,"route_ready":route_ready})
            except Exception:
                pass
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


@frappe.whitelist(methods=["POST"])
def preview_exchange(channel,peer,event,question,expected_revision,confirmation=None):
    """Persist fictional channel conversations only. No carrier or AI requests."""
    gate()
    if not protected_post() or confirmation!="SAVE_FICTIONAL_CHANNEL_EXCHANGE":
        frappe.throw("Explicit fictional exchange authorization required",frappe.PermissionError)
    from abenext_engage.channel_intake import event as normalize_event,exchange_identity,exchange_lock
    from abenext_engage.e4_api import CONV,CF,row
    try:
        incoming=normalize_event(peer,event,question)
        data,revision=load(channel)
        if revision!=expected_revision:
            raise ValueError("Configuration changed")
        secret=hashlib.sha256(("engage-channel-preview:"+frappe.conf.get("encryption_key")).encode()).digest()
        label,name=exchange_identity(secret,channel,data["account"] or "website",incoming,revision)
        with exchange_lock(private_dir(),label):
            current,current_revision=load(channel)
            if current_revision!=revision:
                raise ValueError("Configuration changed")
            agent,source=links(current)
            existing=frappe.db.get_value(CONV,name,CF,as_dict=True)
            if existing:
                if existing.session_label!=label or existing.question!=incoming["text"] or existing.mode!="Offline retrieval":
                    raise ValueError("Event identity conflict")
                return {"saved":True,"duplicate":True,"exchange":row(existing,CF),"external_dispatches":0,"ai_generated":False}
            result=reply(incoming["text"],agent.language,[source])
            doc=frappe.get_doc({"doctype":CONV,"session_label":label,"language":agent.language,"question":incoming["text"],**result})
            doc.flags.engage_offline_exchange=True
            doc.insert(ignore_permissions=True,set_name=name)
            if doc.name!=name:
                raise RuntimeError("Exchange identity mismatch")
            frappe.db.commit()
            return {"saved":True,"duplicate":False,"exchange":row(doc,CF),"agent":agent.agent_name,"ai_provider":agent.ai_provider,"external_dispatches":0,"ai_generated":False}
    except Exception:
        frappe.db.rollback()
        return {"saved":False,"reason":"Exchange not confirmed. Check the saved channel, fictional IDs and Conversation History before retrying."}


def parallel_enabled():
    flag=frappe.conf.get("abenext_engage_parallel_chat_preview")
    return enabled() and type(flag) is int and flag==1

@frappe.whitelist(methods=["POST"])
def preview_ai(channel,peer,event,question,expected_revision,confirmation=None):
    """Explicitly authorized fictional AI exchanges; no external messaging dispatch."""
    gate()
    if not parallel_enabled() or not protected_post() or confirmation!="AUTHORIZE_FICTIONAL_CHANNEL_AI":
        frappe.throw("Protected parallel AI preview authorization required",frappe.PermissionError)
    import subprocess
    from pathlib import Path
    from abenext_engage.channel_intake import event as normalize_event,exchange_identity,exchange_lock
    from abenext_engage.channel_budget import provider_slot,reserve
    from abenext_engage.chat_test_api import selected_profile,EXTRA
    from abenext_engage.common_voice_api import runtime
    from abenext_engage.chat_test_policy import prepare_selected,answer_text,MODE,MAX_TURNS
    from abenext_engage.e4_api import CONV,CF,row
    from abenext_engage.usage_policy import token_pair
    try:
        incoming=normalize_event(peer,event,question)
        data,revision=load(channel)
        if revision!=expected_revision:
            raise ValueError("Configuration changed")
        secret=hashlib.sha256(("engage-channel-preview:"+frappe.conf.get("encryption_key")).encode()).digest()
        namespace,name=exchange_identity(secret,channel,data["account"] or "website",incoming,revision)
        private=private_dir()
        with exchange_lock(private,namespace):
            current,current_revision=load(channel)
            if current_revision!=revision:
                raise ValueError("Configuration changed")
            agent,source=links(current)
            doc,config=selected_profile(current["agent"])
            label="AI-"+hashlib.sha256(json.dumps([namespace,str(doc.modified),config["provider"],config["model"]],separators=(",",":")).encode()).hexdigest()[:32]
            existing=frappe.db.get_value(CONV,name,CF+EXTRA,as_dict=True)
            if existing:
                if existing.session_label!=label or existing.question!=incoming["text"] or existing.mode!=MODE:
                    raise ValueError("Event identity conflict")
                return {"saved":True,"duplicate":True,"exchange":row(existing,CF+EXTRA),"external_dispatches":0,"ai_generated":True}
            history=frappe.get_all(CONV,filters={"session_label":label,"mode":MODE},fields=CF+EXTRA,order_by="turn_number asc, name asc",limit_page_length=MAX_TURNS)
            payload=prepare_selected(label,agent.language,incoming["text"],source,history,config["model"])
            script=Path(frappe.get_app_path("abenext_engage")).parent/"media/selected_chat.py"
            if not runtime().is_file() or not script.is_file():
                raise ValueError("Private runtime unavailable")
            with provider_slot(private):
                # Persist the reservation before the external request. Uncertain attempts are never retried.
                from abenext_engage.provider_credentials import read_cipher,store_cipher
                reserve(private,name,read_cipher,store_cipher)
                from abenext_engage.engage_license_api import licensed_provider_call, confirmed_ai_process
                completed=licensed_provider_call("engage.chat_preview",name,str(current['agent']),{ "payload":payload,"provider":config["provider"],"instructions":str(doc.instructions or "")[:4000]},lambda: subprocess.run([str(runtime()),str(script)],input=json.dumps({"config":config,"payload":payload,"instructions":str(doc.instructions or "")[:4000]},ensure_ascii=False),text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=35,check=True),confirmed=confirmed_ai_process)
                result=json.loads(completed.stdout)
                if result.get("verified") is not True:
                    raise ValueError("Provider result unconfirmed")
                answer=answer_text(result["answer"])
                if load(channel)[1]!=revision:
                    raise ValueError("Configuration changed during request")
                record=frappe.get_doc({"doctype":CONV,"session_label":label,"language":agent.language,"question":payload["question"],"answer":answer,"match_status":"AI assisted","knowledge_source":source["name"],"source_title":source["title"],"source_modified":str(source["modified"]),"mode":MODE,"ai_model":config["model"],"turn_number":len(history)+1,"usage_json":json.dumps(token_pair(result.get("usage")))})
                record.flags.engage_ai_exchange=True
                record.insert(ignore_permissions=True,set_name=name)
                if record.name!=name:
                    raise RuntimeError("Exchange identity mismatch")
                frappe.db.commit()
                return {"saved":True,"duplicate":False,"exchange":row(record,CF+EXTRA),"external_dispatches":0,"ai_generated":True,"grounding_verified":False}
    except Exception:
        frappe.db.rollback()
        return {"saved":False,"reason":"AI exchange not confirmed. Check route, session limit, preview budget and charges. Do not reuse an uncertain event or automatically retry."}


@frappe.whitelist(methods=["POST"])
def verify_connection(channel,expected_revision,confirmation=None):
    """Read-only account check using saved credentials. No webhook setup or dispatch."""
    gate()
    if not protected_post() or confirmation!="AUTHORIZE_CHANNEL_ACCOUNT_READ":
        frappe.throw("Explicit protected account-read authorization required",frappe.PermissionError)
    from abenext_engage.channel_verify import verify
    try:
        with attempt_lock(private_dir()):
            data,revision=load(channel)
            if revision!=expected_revision:
                return {"verified":False,"reason":"Configuration changed; reload first.","live_enabled":False}
            links(data)
            from abenext_engage.engage_license_api import licensed_provider_call
            import uuid
            result=licensed_provider_call("engage.provider_verification",str(uuid.uuid4()),channel,{"channel":channel,"account":data["account"],"revision":revision},lambda:verify(data),action="sync",meter=None,units=0,confirmed=lambda r:r.get("verified") is True)
            if load(channel)[1]!=revision:
                return {"verified":False,"reason":"Configuration changed during verification.","live_enabled":False}
            return {**result,"live_enabled":False}
    except Exception:
        return {"verified":False,"reason":"Connection check unavailable; review saved settings.","live_enabled":False}


def test_send_channels():
    """Dedicated operator test site only; no automatic sends."""
    from abenext_engage.channel_send import eligible
    if not enabled() or frappe.local.site.lower().rstrip(".")=="abenext.com":
        return []
    e1_flag=frappe.conf.get("abenext_engage_e1_test")
    if set(frappe.get_installed_apps())!={"frappe","abenext_engage"} or not (e1_flag is None or type(e1_flag) is int and e1_flag==0):
        return []
    return eligible(frappe.conf.get("abenext_engage_channel_send_test"),frappe.conf.get("abenext_engage_channel_test_recipients"))

@frappe.whitelist(methods=["POST"])
def test_send(channel,expected_revision,confirmation=None):
    """One fixed fictional message per channel/account/approved recipient; no AI or auto-reply."""
    gate()
    if channel not in test_send_channels() or not protected_post() or confirmation!="AUTHORIZE_ONE_CHANNEL_TEST_SEND":
        frappe.throw("Explicit isolated test-send authorization required",frappe.PermissionError)
    from abenext_engage.channel_send import recipient_for,send_once,attempt_key
    from abenext_engage.channel_verify import verify
    from abenext_engage.channel_budget import private_lock
    import os
    try:
        private=private_dir()
        with attempt_lock(private):
            data,revision=load(channel)
            if revision!=expected_revision:
                return {"accepted":False,"reason":"Configuration changed. Reload first."}
            links(data)
            approved=frappe.conf.get("abenext_engage_channel_test_recipients")
            recipient=recipient_for(channel,approved,data["account"])
            from abenext_engage.engage_license_api import licensed_provider_call
            import uuid
            if not licensed_provider_call("engage.provider_verification",str(uuid.uuid4()),channel,{"channel":channel,"account":data["account"],"revision":revision},lambda:verify(data),action="sync",meter=None,units=0,confirmed=lambda r:r.get("verified") is True).get("verified"):
                return {"accepted":False,"reason":"Saved account identity could not be verified."}
            key=attempt_key(channel,data["account"],recipient)
            marker=private/("engage-channel-send-"+key+".attempt")
            # Never automatically retry or clear a reservation, even on timeout.
            with private_lock(private,"engage-channel-send-test.lock"):
                fd=os.open(marker,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
                with os.fdopen(fd,"w") as stream:
                    stream.write("reserved\n")
                    stream.flush()
                    os.fsync(stream.fileno())
            from abenext_engage.channel_send import TEXT
            page_id=approved[channel]["page_id"] if channel=="instagram" else None
            result=licensed_provider_call("engage.messages",["test-send",key],channel,{"channel":channel,"account":data["account"],"recipient":recipient,"page_id":page_id,"text":TEXT,"revision":revision},lambda:send_once(data,recipient,page_id=page_id),action="send",meter="messages.count",units=1,confirmed=lambda r:r.get("accepted") is True)
            return {**result,"live_enabled":False}
    except FileExistsError:
        return {"accepted":False,"reason":"Test attempt already reserved. Reconcile provider history; no resend.","live_enabled":False}
    except Exception:
        return {"accepted":False,"reason":"Test result not confirmed. Inspect provider history before taking further action.","live_enabled":False}


@frappe.whitelist(methods=["POST"])
def rehearse_callback(channel,expected_revision,confirmation=None):
    """Generate internal synthetic signed callbacks and exercise routing without HTTP ingress."""
    gate()
    if not protected_post() or confirmation!="REHEARSE_FICTIONAL_CALLBACK":
        frappe.throw("Explicit offline callback rehearsal authorization required",frappe.PermissionError)
    from abenext_engage.channel_rehearsal import rehearse
    try:
        with attempt_lock(private_dir()):
            data,revision=load(channel)
            if revision!=expected_revision:
                raise ValueError("Configuration changed")
            agent,source=links(data)
            return rehearse(channel,agent.language,source)
    except Exception:
        return {"passed":False,"reason":"Callback rehearsal unavailable; verify saved agent and source."}


@frappe.whitelist(methods=["POST"])
def queue_rehearsal(channel,expected_revision,event_id,confirmation=None):
    """Persist one synthetic incoming event and process it locally, without external I/O."""
    gate()
    if not protected_post() or confirmation!="QUEUE_FICTIONAL_CALLBACK":
        frappe.throw("Explicit protected fictional inbox authorization required",frappe.PermissionError)
    from abenext_engage.channel_inbox import rehearsal_event,enqueue,process,status as inbox_status
    from abenext_engage.channel_budget import private_lock
    try:
        with attempt_lock(private_dir()):
            data,revision=load(channel)
            if revision!=expected_revision:
                raise ValueError("Configuration changed")
            agent,source=links(data)
            private=private_dir()
            key=hashlib.sha256(("engage-inbox-v1:"+frappe.conf.get("encryption_key")).encode()).digest()
            record=rehearsal_event(key,channel,data["account"] or "website",revision,event_id,str(source["modified"]),agent.language)
            with private_lock(private,"engage-inbox-rehearsal.lock"):
                entry,duplicate=enqueue(private,record)
                if entry["state"]=="Queued":
                    if load(channel)[1]!=revision:
                        raise ValueError("Configuration changed")
                    entry=process(private,record,source)
                return {"saved":True,"duplicate":duplicate,"state":entry["state"],"match_status":entry["match_status"],"counts":inbox_status(private),"external_dispatches":0,"live_enabled":False}
    except Exception:
        return {"saved":False,"reason":"Fictional inbox result unconfirmed. Check event ID, saved configuration, source revision or inbox limit; do not reset replay records."}


def staging_whatsapp_reply(confirmation=None,approval_digest=None):
    """CLI only, isolated approved test recipient; not public webhook ingress."""
    gate()
    if (getattr(frappe.local,"request",None) or "whatsapp" not in test_send_channels()
            or confirmation not in ("REVIEW_SIGNED_WHATSAPP_REPLY","SEND_SIGNED_WHATSAPP_REPLY")):
        raise PermissionError("Explicit isolated WhatsApp staging authorization required")
    import base64
    import os
    import stat
    from abenext_engage.channel_send import whatsapp_reply_plan,send_once
    from abenext_engage.channel_verify import verify
    from abenext_engage.channel_budget import reserve
    private=private_dir()
    with attempt_lock(private):
        data,revision=load("whatsapp")
        agent,source=links(data)
        fd=os.open(private/"engage-whatsapp-inbound.json",os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as stream:
            info=os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077 or not 0<info.st_size<=90000:
                raise ValueError("Protected staging callback file required")
            envelope=json.loads(stream.read(90001))
        if not isinstance(envelope,dict) or set(envelope)!={"raw_b64","signature"}:
            raise ValueError("Exact signed callback envelope required")
        raw=base64.b64decode(envelope["raw_b64"],validate=True)
        approved=frappe.conf.get("abenext_engage_channel_test_recipients")
        plan=whatsapp_reply_plan(data,raw,envelope["signature"],source,agent.language,approved)
        payload=json.dumps([revision,str(source.modified),str(agent.agent_name),plan],sort_keys=True,separators=(",",":")).encode()
        digest=hashlib.sha256(payload).hexdigest()
        if confirmation=="REVIEW_SIGNED_WHATSAPP_REPLY":
            return {"review_required":True,"approval_digest":digest,"recipient":plan["recipient"],
                    "answer":plan["answer"],"external_dispatches":0}
        if approval_digest!=digest:
            raise PermissionError("Review the exact reply and recipient before sending")
        from abenext_engage.engage_license_api import licensed_provider_call
        import uuid
        if not licensed_provider_call("engage.provider_verification",str(uuid.uuid4()),"whatsapp",{"channel":"whatsapp","account":data["account"],"revision":revision},lambda:verify(data),action="sync",meter=None,units=0,confirmed=lambda r:r.get("verified") is True).get("verified"):
            raise PermissionError("Provider account identity unconfirmed")
        if load("whatsapp")[1]!=revision or links(data)[1].modified!=source.modified:
            raise PermissionError("Saved route or source changed")
        if whatsapp_reply_plan(data,raw,envelope["signature"],source,agent.language,approved)!=plan:
            raise PermissionError("Signed reply changed or expired")
        # Persist a one-shot claim before network I/O. No automatic retry, including uncertainty.
        event=hashlib.sha256(json.dumps(["whatsapp-reply",data["account"],plan["event_id"]],separators=(",",":")).encode()).hexdigest()[:32]
        reserve(private,event,read_cipher,store_cipher)
        return licensed_provider_call("engage.messages",["reviewed-whatsapp-reply",event],"whatsapp",{"account":data["account"],"revision":revision,"plan":plan},lambda:send_once(data,plan["recipient"],reply_plan=plan),action="send",meter="messages.count",units=1,confirmed=lambda r:r.get("accepted") is True)
