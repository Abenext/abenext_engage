"""Isolated no-dial credential policy and fixed-origin Twilio account read."""
import base64
import json
import re
import ssl
import urllib.error
import urllib.request

CONFIRM = "AUTHORIZED_PROVIDER_ACCOUNT_READ"


def allowed(site, apps, user, flag, e1_flag):
    return (isinstance(site, str) and site.lower().rstrip(".") != "abenext.com"
            and set(apps) == {"frappe", "abenext_engage"} and user == "Administrator"
            and type(flag) is int and flag == 1 and (e1_flag is None or type(e1_flag) is int and e1_flag == 0))


def validate_credentials(sid, token):
    if not isinstance(sid,str) or not re.fullmatch(r"AC[0-9a-fA-F]{32}",sid):
        raise ValueError("Invalid account identifier")
    if not isinstance(token,str) or not re.fullmatch(r"[A-Za-z0-9]{20,64}",token):
        raise ValueError("Invalid auth token format")
    return sid, token


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def account_read(sid, token, opener=None):
    """Only GET the account metadata; discard all remote content except matched status."""
    sid,token=validate_credentials(sid,token)
    if opener is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),
                                           urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    request=urllib.request.Request("https://api.twilio.com/2010-04-01/Accounts/"+sid+".json",
                                   headers={"Authorization":"Basic "+base64.b64encode((sid+":"+token).encode("ascii")).decode("ascii"),
                                            "Accept":"application/json","Accept-Encoding":"identity"},method="GET")
    try:
        with opener.open(request,timeout=10) as response:
            if response.status!=200:
                return {"state":"Unverified","reason":"Unexpected provider response"}
            raw=response.read(65537)
            if len(raw)>65536:
                return {"state":"Unverified","reason":"Provider response exceeds limit"}
            payload=json.loads(raw)
            if not isinstance(payload,dict) or payload.get("sid")!=sid:
                return {"state":"Unverified","reason":"Account identity not confirmed"}
            if payload.get("status")=="active":
                return {"state":"Account access verified","reason":"Active account metadata read; no call or number capability tested"}
            return {"state":"Unverified","reason":"Account not active"}
    except urllib.error.HTTPError as exc:
        code=exc.code
        exc.close()
        return {"state":"Unverified","reason":"Authentication or authorization rejected" if code in (401,403) else "Provider request unsuccessful"}
    except (OSError,ValueError,TypeError):
        return {"state":"Unverified","reason":"Provider connection or response failed"}
