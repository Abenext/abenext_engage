"""Pure channel draft policy; no network or public message handling."""
import hashlib
import hmac
import json
import re
from abenext_engage.agent_policy import valid_id
from abenext_engage.e2_policy import text_value

CHANNELS={
    "whatsapp":"WhatsApp Business API",
    "website":"Website Live Chat",
    "messenger":"Facebook Messenger",
    "instagram":"Instagram Messaging",
    "telegram":"Telegram",
}
META=("whatsapp","messenger","instagram")
SECRETS=("token","secret","verify_token")

def validate(channel,values,previous=None):
    if channel not in CHANNELS or not isinstance(values,dict) or set(values)!={"label","agent","source","account",*SECRETS}:
        raise ValueError("Invalid channel configuration")
    label=text_value(values["label"],80,True)
    if not valid_id(values["agent"]) or not (valid_id(values["source"]) or (channel=="website" and values["source"]=="")):
        raise ValueError("Select a saved agent and reviewed knowledge source")
    account=values["account"]
    if not isinstance(account,str):
        raise ValueError("Invalid account")
    for key,limit in (("token",900),("secret",200),("verify_token",160)):
        if not isinstance(values[key],str) or len(values[key])>limit or (values[key] and not re.fullmatch(r"[!-~]+",values[key])):
            raise ValueError("Invalid credential format")
    credentials={key:values[key] for key in SECRETS}
    if channel=="website":
        if account or any(credentials.values()):
            raise ValueError("Website draft does not require external credentials")
    else:
        if not re.fullmatch(r"[0-9]{1,32}",account):
            raise ValueError("Use the numeric channel account identifier")
        if not any(credentials.values()) and previous and previous.get("account")==account:
            credentials={key:previous.get(key,"") for key in SECRETS}
        if channel in META:
            if not all(credentials.values()):
                raise ValueError("Meta account, access token, app secret and verification token required")
        else:
            if not re.fullmatch(r"[0-9]{1,32}:[A-Za-z0-9_-]{20,120}",credentials["token"]) or credentials["token"].split(":")[0]!=account:
                raise ValueError("Telegram bot ID must match token")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,200}",credentials["secret"]) or credentials["verify_token"]:
                raise ValueError("Telegram webhook secret required; no Meta verify token")
    return {"channel":channel,"label":label,"agent":values["agent"],"source":values["source"],"account":account,**credentials}

def public(data):
    return {key:data[key] for key in ("channel","label","agent","source","account")}

def conversation_key(site_key,channel,account,peer):
    """Opaque namespace for future per-conversation workers; never trust a client-provided key."""
    if channel not in CHANNELS or not isinstance(site_key,bytes) or len(site_key)<32:
        raise ValueError("Site key and channel required")
    for value in (account,peer):
        if not isinstance(value,str) or not value or len(value)>128 or any(ord(c)<32 or ord(c)==127 for c in value):
            raise ValueError("Invalid conversation identity")
    body=json.dumps([channel,account,peer],separators=(",",":")).encode()
    return hmac.new(site_key,body,hashlib.sha256).hexdigest()
