"""Fixed-origin, read-only messaging account identity checks.

No outbound messages, webhook mutation, arbitrary URLs, or raw provider response exposure.
"""
import json
import re
import ssl
import urllib.error
import urllib.request
from abenext_engage.gemini_policy import NoRedirect

GRAPH_VERSION="v25.0"
MAX_BODY=65536

def request_for(profile):
    channel=profile["channel"]
    account=profile["account"]
    token=profile["token"]
    if not isinstance(account,str) or not re.fullmatch(r"[0-9]{1,32}",account):
        raise ValueError("Numeric account required")
    if not isinstance(token,str) or not re.fullmatch(r"[!-~]{8,900}",token):
        raise ValueError("Invalid token")
    headers={"Accept":"application/json","Accept-Encoding":"identity"}
    if channel=="telegram":
        if not re.fullmatch(r"[0-9]{1,32}:[A-Za-z0-9_-]{20,120}",token) or token.split(":")[0]!=account:
            raise ValueError("Bot ID mismatch")
        url="https://api.telegram.org/bot"+token+"/getMe"
    else:
        # Facebook Login integration only. Do not guess alternate token hosts.
        base="https://graph.facebook.com/"+GRAPH_VERSION+"/"
        if channel=="whatsapp":
            url=base+account+"?fields=id,verified_name"
        elif channel=="messenger":
            url=base+"me?fields=id,name"
        elif channel=="instagram":
            url=base+account+"?fields=id,username"
        else:
            raise ValueError("Unsupported channel")
        headers["Authorization"]="Bearer "+token
    return urllib.request.Request(url,headers=headers,method="GET")

def verify(profile,opener=None):
    def fail(reason):
        return {"verified":False,"reason":reason}
    try:
        channel=profile["channel"]
        if channel=="website":
            return {"verified":False,"local_ready":True,"reason":"Saved agent and knowledge route available; public website widget not verified."}
        request=request_for(profile)
        if opener is None:
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        with opener.open(request,timeout=10) as response:
            raw=response.read(MAX_BODY+1)
            if response.status!=200 or not raw or len(raw)>MAX_BODY:
                return fail("Unexpected provider response")
            data=json.loads(raw)
        if not isinstance(data,dict) or data.get("error"):
            return fail("Provider rejected account check")
        if channel=="telegram":
            bot=data.get("result")
            if data.get("ok") is not True or not isinstance(bot,dict) or bot.get("is_bot") is not True or str(bot.get("id"))!=profile["account"]:
                return fail("Bot identity not confirmed")
        else:
            label={"whatsapp":"verified_name","messenger":"name","instagram":"username"}[channel]
            if str(data.get("id"))!=profile["account"] or not isinstance(data.get(label),str) or not data[label].strip():
                return fail("Selected account identity not confirmed")
        return {"verified":True,"reason":"Account identity returned; messaging permissions, webhook setup and delivery not tested."}
    except urllib.error.HTTPError as exc:
        code=exc.code
        exc.close()
        return fail({401:"Authentication rejected",403:"Permission rejected",404:"Account not found",429:"Rate limited"}.get(code,"Provider request unsuccessful"))
    except Exception:
        # Telegram tokens occur in the required API path; never surface URL or exception text.
        return fail("Account verification unavailable")
