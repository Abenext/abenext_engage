"""Proposed Central Server grant exchange. No telephone or provider actions."""
import base64
import hashlib
import hmac
import secrets
import time
import json
import re
import urllib.request
from urllib.parse import urlsplit
from abenext_engage.live_authorization_policy import verify_grant,check_settings

ENDPOINT="/api/method/abenext_server.api.process"

def origin(value):
    if not isinstance(value,str) or len(value)>253:
        raise ValueError("Configured HTTPS central origin required")
    u=urlsplit(value)
    if u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (None,443) or u.path or u.query or u.fragment:
        raise ValueError("Exact HTTPS origin required")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]+",u.hostname) or "." not in u.hostname:
        raise ValueError("Central hostname required")
    return value

def credentials(key,secret):
    if any(not isinstance(x,str) or not re.fullmatch(r"[A-Za-z0-9_-]{10,128}",x) for x in (key,secret)):
        raise ValueError("Invalid dedicated API credentials")
    return {"key":key,"secret":secret}

def decode(value,size):
    if not isinstance(value,str) or len(value)>256:
        raise ValueError("Invalid encoded key or signature")
    result=base64.b64decode(value,validate=True)
    if len(result)!=size:
        raise ValueError("Invalid key or signature length")
    return result

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def accept_response(data,key,site,digest,settings,*,now=None):
    if not isinstance(data,dict) or set(data)!={"message"} or not isinstance(data["message"],dict):
        raise ValueError("Invalid central response")
    reply=data["message"]
    if set(reply)!={"ok","grant","signature"} or reply["ok"] is not True:
        raise ValueError("Grant refused")
    grant=verify_grant(reply["grant"],decode(reply["signature"],64),decode(key,32),site,digest,now=now)
    import datetime as dt
    if dt.datetime.fromisoformat(grant["expires"])-dt.datetime.fromisoformat(grant["not_before"])>dt.timedelta(minutes=5):
        raise ValueError("Short-lived central grant required")
    check_settings(grant,settings)
    return grant

def fetch_grant(central,key,auth,site,digest,settings):
    url=origin(central)+ENDPOINT
    decode(key,32)
    token=credentials(auth["key"],auth["secret"])
    body=json.dumps({"site_url":site,"task":"engage.grant","timestamp":int(time.time()),
                     "nonce":secrets.token_hex(24),"payload":{"route_digest":digest}},separators=(",",":")).encode()
    signature=hmac.new(token["secret"].encode("utf-8"),body,hashlib.sha256).hexdigest()
    req=urllib.request.Request(url,data=body,headers={"Content-Type":"application/json","Accept":"application/json",
                              "X-Abenext-License":token["key"],"X-Abenext-Signature":signature},method="POST")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=8) as res:
        raw=res.read(16385)
        if res.status!=200 or len(raw)>16384:raise ValueError("Invalid grant response")
    data=json.loads(raw)
    message=data.get("message") if isinstance(data,dict) else None
    if not isinstance(message,dict) or message.get("ok") is not True:
        raise ValueError("Central license refused")
    result=message.get("result")
    if not isinstance(result,dict) or set(result)!={"grant","signature"}:
        raise ValueError("Invalid signed central grant")
    return accept_response({"message":{"ok":True,**result}},key,site,digest,settings)
