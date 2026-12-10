"""Isolated one-shot fixed-message transport, not production delivery.

Only approved private test recipients. No templates, arbitrary content, retries,
bulk messages, forwarding, public ingress or automatic reply.
"""
import hashlib
import json
import re
import ssl
import urllib.request
import urllib.error
from abenext_engage.channel_verify import GRAPH_VERSION
from abenext_engage.gemini_policy import NoRedirect

SUPPORTED=("whatsapp","telegram","messenger","instagram")
TEXT="Abenext Engage authorized test message. No action is required."
MAX_BODY=65536

def recipient_for(channel,approved,account):
    if channel not in SUPPORTED or not isinstance(approved,dict):
        raise ValueError("Approved test channel required")
    item=approved.get(channel)
    if not isinstance(item,dict) or set(item)!=({"account","recipient","page_id"} if channel=="instagram" else {"account","recipient"}):
        raise ValueError("Exact approved account and recipient required")
    if not isinstance(account,str) or not re.fullmatch(r"[0-9]{1,32}",account) or item["account"]!=account:
        raise ValueError("Account not authorized")
    if channel=="instagram":
        page=item["page_id"]
        if not isinstance(page,str) or not re.fullmatch(r"[1-9][0-9]{0,31}",page) or page==account:
            raise ValueError("Approved linked Facebook Page ID required")
    recipient=item["recipient"]
    pattern={"whatsapp":r"[1-9][0-9]{7,14}","telegram":r"[1-9][0-9]{0,15}","messenger":r"[1-9][0-9]{0,31}","instagram":r"[1-9][0-9]{0,31}"}[channel]
    if not isinstance(recipient,str) or not re.fullmatch(pattern,recipient) or recipient==account:
        raise ValueError("Invalid private test recipient")
    return recipient

def eligible(flag,approved):
    if type(flag) is not int or flag!=1 or not isinstance(approved,dict):
        return []
    output=[]
    for channel in SUPPORTED:
        try:
            recipient_for(channel,approved,approved[channel]["account"])
            output.append(channel)
        except (KeyError,TypeError,ValueError):
            continue
    return output

def attempt_key(channel,account,recipient):
    return hashlib.sha256(json.dumps([channel,account,recipient],separators=(",",":")).encode()).hexdigest()

def request_for(profile,recipient,page_id=None):
    channel=profile["channel"]
    account=profile["account"]
    approval={"account":account,"recipient":recipient}
    if channel=="instagram":
        approval["page_id"]=page_id
    elif page_id is not None:
        raise ValueError("Unexpected Page binding")
    recipient_for(channel,{channel:approval},account)
    token=profile["token"]
    if not isinstance(token,str) or not re.fullmatch(r"[!-~]{8,900}",token):
        raise ValueError("Invalid token")
    headers={"Accept":"application/json","Content-Type":"application/json","Accept-Encoding":"identity"}
    if channel=="telegram":
        if not re.fullmatch(r"[0-9]{1,32}:[A-Za-z0-9_-]{20,120}",token) or token.split(":")[0]!=account:
            raise ValueError("Bot ID mismatch")
        url="https://api.telegram.org/bot"+token+"/sendMessage"
        body={"chat_id":int(recipient),"text":TEXT,"disable_notification":True}
    else:
        url="https://graph.facebook.com/"+GRAPH_VERSION+"/"+(page_id if channel=="instagram" else account)+"/messages"
        headers["Authorization"]="Bearer "+token
        if channel in ("messenger","instagram"):
            body={"recipient":{"id":recipient},"message":{"text":TEXT}}
            if channel=="messenger":
                body["messaging_type"]="RESPONSE"
        else:
            body={"messaging_product":"whatsapp","recipient_type":"individual","to":recipient,"type":"text","text":{"body":TEXT,"preview_url":False}}
    return urllib.request.Request(url,data=json.dumps(body,separators=(",",":")).encode(),headers=headers,method="POST")

def whatsapp_reply_plan(profile,raw,signature,source,language,approved,*,now=None):
    """One signed recent incoming text, bound to an approved staging recipient."""
    import time
    from abenext_engage.channel_intake import decode
    from abenext_engage.e4_policy import reply
    from abenext_engage.e2_policy import text_value
    if profile.get("channel")!="whatsapp":
        raise ValueError("WhatsApp route required")
    recipient=recipient_for("whatsapp",approved,profile["account"])
    events=decode("whatsapp",raw,signature,profile["secret"],profile["account"])
    if len(events)!=1 or events[0]["peer"]!=recipient:
        raise ValueError("Exactly one signed message from the approved recipient required")
    try:
        body=json.loads(raw)
        entries=body["entry"]
        if len(entries)!=1 or len(entries[0]["changes"])!=1:
            raise ValueError("Single callback required")
        messages=entries[0]["changes"][0]["value"]["messages"]
        if len(messages)!=1 or messages[0]["id"]!=events[0]["event_id"]:
            raise ValueError("Exact message required")
        stamp=messages[0]["timestamp"]
        if not isinstance(stamp,str) or not re.fullmatch(r"[0-9]{1,12}",stamp):
            raise ValueError("Provider timestamp required")
        age=(time.time() if now is None else now)-int(stamp)
        if not 0<=age<23*3600:
            raise ValueError("Reply window closed or timestamp in future")
    except (KeyError,TypeError,IndexError) as exc:
        raise ValueError("Invalid signed WhatsApp callback") from exc
    result=reply(events[0]["text"],language,[source])
    if result["match_status"] not in ("FAQ match","Document excerpt"):
        raise ValueError("No reviewed reply; operator handoff required")
    return {"recipient":recipient,"event_id":events[0]["event_id"],
            "answer":text_value(result["answer"],2000,True),"timestamp":int(stamp)}


def whatsapp_reply_request(profile,plan):
    if profile.get("channel")!="whatsapp" or set(plan)!={"recipient","event_id","answer","timestamp"}:
        raise ValueError("Exact WhatsApp reply plan required")
    from abenext_engage.e2_policy import text_value
    from abenext_engage.channel_intake import identifier
    request=request_for(profile,plan["recipient"])
    body=json.loads(request.data)
    body["context"]={"message_id":identifier(plan["event_id"],256)}
    body["text"]["body"]=text_value(plan["answer"],2000,True)
    return urllib.request.Request(request.full_url,data=json.dumps(body,separators=(",",":")).encode(),
                                  headers=dict(request.header_items()),method="POST")


def send_once(profile,recipient,opener=None,page_id=None,*,reply_plan=None):
    def uncertain():
        return {"accepted":False,"reason":"Provider acceptance unconfirmed. Reconcile provider history; no automatic resend."}
    try:
        if reply_plan is not None:
            if page_id is not None or reply_plan["recipient"]!=recipient:raise ValueError("Reply recipient mismatch")
            request=whatsapp_reply_request(profile,reply_plan)
        else:
            request=request_for(profile,recipient,page_id)
        if opener is None:
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        if profile["channel"]=="instagram":
            from abenext_engage.instagram_binding import verified_page
            if not verified_page(profile,page_id,opener):
                return {"accepted":False,"reason":"Approved Page and Instagram account binding could not be verified; no message sent."}
        with opener.open(request,timeout=10) as response:
            raw=response.read(MAX_BODY+1)
            if response.status!=200 or not raw or len(raw)>MAX_BODY:
                return uncertain()
            data=json.loads(raw)
        if not isinstance(data,dict) or data.get("error"):
            return uncertain()
        if profile["channel"]=="telegram":
            result=data.get("result")
            if data.get("ok") is not True or not isinstance(result,dict):
                return uncertain()
            chat=result.get("chat") or {}
            if str(chat.get("id"))!=recipient or chat.get("type")!="private" or type(result.get("message_id")) is not int or result["message_id"]<=0 or result.get("text")!=TEXT:
                return uncertain()
        elif profile["channel"] in ("messenger","instagram"):
            if str(data.get("recipient_id"))!=recipient or not isinstance(data.get("message_id"),str) or not data["message_id"]:
                return uncertain()
        else:
            contacts=data.get("contacts")
            messages=data.get("messages")
            if data.get("messaging_product")!="whatsapp" or not isinstance(contacts,list) or len(contacts)!=1 or not isinstance(messages,list) or len(messages)!=1:
                return uncertain()
            if str(contacts[0].get("wa_id"))!=recipient or not isinstance(messages[0].get("id"),str) or not messages[0]["id"]:
                return uncertain()
        return {"accepted":True,"reason":("Provider accepted one reviewed staging reply." if reply_plan is not None else "Provider accepted one fixed test message.")+" Recipient delivery/read status not verified."}
    except urllib.error.HTTPError as exc:
        exc.close()
        return uncertain()
    except Exception:
        return uncertain()
