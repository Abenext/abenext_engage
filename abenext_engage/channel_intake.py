"""Bounded provider payload normalization and isolated fictional exchange identity.

Not an HTTP endpoint. No provider requests, external delivery, or raw payload persistence.
"""
import fcntl
import hashlib
import hmac
import json
import os
import re
import stat
from contextlib import contextmanager
from pathlib import Path
from abenext_engage.chat_channel_policy import META,conversation_key
from abenext_engage.e2_policy import text_value

MAX_BODY=65536
MAX_EVENTS=32

def identifier(value,limit=128):
    if type(value) is int:
        value=str(value)
    if not isinstance(value,str) or not 1<=len(value)<=limit or not re.fullmatch(r"[A-Za-z0-9_.:=+/-]+",value):
        raise ValueError("Invalid event identity")
    return value

def event(peer,event_id,text):
    return {"peer":identifier(peer),"event_id":identifier(event_id,256),"text":text_value(text,500,True)}

def fictional_event(peer,event_id,text):
    if not all(isinstance(v,str) and re.fullmatch(r"TEST-[A-Za-z0-9_-]{1,40}",v) for v in (peer,event_id)):
        raise ValueError("Fictional TEST- identities required")
    return event(peer,event_id,text)

def decode(channel,raw,signature,secret,account):
    """Malformed or oversized callbacks always fail as a validation error."""
    try:
        return _decode(channel,raw,signature,secret,account)
    except (AttributeError,KeyError,TypeError,ValueError,RecursionError,UnicodeError):
        raise ValueError("Invalid callback payload or authentication") from None

def _decode(channel,raw,signature,secret,account):
    if channel not in (*META,"telegram") or not isinstance(raw,bytes) or not 0<len(raw)<=MAX_BODY or not isinstance(secret,str) or not secret or not isinstance(signature,str) or len(signature)>256:
        raise ValueError("Invalid callback")
    if channel in META:
        expected="sha256="+hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest()
    else:
        expected=secret
    if not hmac.compare_digest(expected.encode(),signature.encode()):
        raise ValueError("Invalid callback authentication")
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key]=value
        return result
    data=json.loads(raw,object_pairs_hook=unique)
    if not isinstance(data,dict):
        raise ValueError("Invalid payload")
    output=[]
    if channel=="telegram":
        message=data.get("message")
        if not isinstance(message,dict):
            return []
        chat=message.get("chat") or {}
        sender=message.get("from") or {}
        if chat.get("type")!="private" or sender.get("is_bot") is not False or str(chat.get("id"))!=str(sender.get("id")):
            return []
        if isinstance(message.get("text"),str):
            output.append(event(chat["id"],data["update_id"],message["text"]))
        return output
    if data.get("object")!={"whatsapp":"whatsapp_business_account","messenger":"page","instagram":"instagram"}[channel]:
        raise ValueError("Unexpected channel object")
    for entry in data.get("entry",[]):
        if channel=="whatsapp":
            for change in entry.get("changes",[]):
                value=change.get("value") or {}
                if change.get("field")!="messages" or str((value.get("metadata") or {}).get("phone_number_id"))!=account:
                    continue
                for message in value.get("messages",[]):
                    if message.get("type")=="text":
                        output.append(event(message["from"],message["id"],message["text"]["body"]))
                        if len(output)>MAX_EVENTS:
                            raise ValueError("Too many messages")
        else:
            if str(entry.get("id"))!=account:
                continue
            for item in entry.get("messaging",[]):
                msg=item.get("message") or {}
                peer=(item.get("sender") or {}).get("id")
                if str((item.get("recipient") or {}).get("id"))!=account or str(peer)==account or msg.get("is_echo") or msg.get("is_deleted") or not isinstance(msg.get("text"),str):
                    continue
                output.append(event(peer,msg["mid"],msg["text"]))
                if len(output)>MAX_EVENTS:
                    raise ValueError("Too many messages")
        if len(output)>MAX_EVENTS:
            raise ValueError("Too many messages")
    if len(output)>MAX_EVENTS:
        raise ValueError("Too many messages")
    return output

def exchange_identity(site_key,channel,account,incoming,revision):
    if not isinstance(revision,str) or not re.fullmatch(r"[a-f0-9]{64}",revision):
        raise ValueError("Invalid configuration revision")
    namespace=conversation_key(site_key,channel,account,incoming["peer"])
    # A new configuration revision creates a new conversation namespace.
    label="TEST-CH-"+hmac.new(site_key,(namespace+":"+revision).encode(),hashlib.sha256).hexdigest()[:32]
    # Event ID stays stable across configuration edits, so replay cannot silently create a new record.
    name=hmac.new(site_key,json.dumps([channel,account,incoming["event_id"]],separators=(",",":")).encode(),hashlib.sha256).hexdigest()[:32]
    return label,name

@contextmanager
def exchange_lock(private,label):
    """64 site-private lock stripes: bounded files, independent of the voice preview lock."""
    if not isinstance(label,str) or not re.fullmatch(r"TEST-CH-[a-f0-9]{32}",label):
        raise ValueError("Invalid conversation namespace")
    stripe=int(hashlib.sha256(label.encode()).hexdigest()[:4],16)%64
    fd=os.open(Path(private)/("engage-chat-preview-%02d.lock"%stripe),os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    with os.fdopen(fd,"a") as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
            raise RuntimeError("Unsafe lock")
        fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
