"""Synthetic callback exercise. No saved credential, real peer or external network."""
import hashlib
import hmac
import json
from abenext_engage.channel_intake import decode,fictional_event,exchange_identity
from abenext_engage.e4_policy import reply

def fixture(channel,text):
    if channel=="whatsapp":
        return {"object":"whatsapp_business_account","entry":[{"changes":[{"field":"messages","value":{"metadata":{"phone_number_id":"123"},"messages":[{"from":"456","id":"wamid.test","type":"text","text":{"body":text}}]}}]}]}
    if channel in ("messenger","instagram"):
        return {"object":"page" if channel=="messenger" else "instagram","entry":[{"id":"123","messaging":[{"sender":{"id":"456"},"recipient":{"id":"123"},"message":{"mid":"m_test","text":text}}]}]}
    if channel=="telegram":
        return {"update_id":42,"message":{"chat":{"id":456,"type":"private"},"from":{"id":456,"is_bot":False},"text":text}}
    raise ValueError("Unknown channel")

def rehearse(channel,language,source):
    text="Fictional callback test"
    checks=[]
    if channel=="website":
        incoming=fictional_event("TEST-CUSTOMER","TEST-EVENT",text)
        checks.append("Local fictional message validated")
    else:
        raw=json.dumps(fixture(channel,text),separators=(",",":")).encode()
        secret="synthetic-rehearsal-only"
        signature=secret if channel=="telegram" else "sha256="+hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest()
        records=decode(channel,raw,signature,secret,"123")
        if len(records)!=1 or records[0]["text"]!=text or records[0]["peer"]!="456":
            raise RuntimeError("Unexpected normalized message")
        try:
            decode(channel,raw,"invalid",secret,"123")
        except ValueError:
            checks.append("Invalid signature rejected")
        else:
            raise RuntimeError("Signature rejection failed")
        incoming=records[0]
        checks.append("Valid callback normalized")
    key=b"fictional-rehearsal-key-not-for-real-use"
    account="website" if channel=="website" else "123"
    label,name=exchange_identity(key,channel,account,incoming,"a"*64)
    if (label,name)!=exchange_identity(key,channel,account,incoming,"a"*64):
        raise RuntimeError("Replay identity mismatch")
    other=exchange_identity(key,channel,account,{**incoming,"peer":"TEST-OTHER"},"a"*64)
    if other[0]==label:
        raise RuntimeError("Conversation isolation failed")
    checks.extend(["Replay identity stable","Different peer isolated"])
    result=reply(text,language,[source])
    return {"passed":True,"checks":[*checks,"Offline route: "+result["match_status"]],"external_dispatches":0,"persisted":False,"live_enabled":False}
