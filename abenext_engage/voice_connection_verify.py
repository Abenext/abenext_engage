"""Read-only voice provider adapter registry. Never dial, mutate or follow redirects."""
import base64
import json
import re
import ssl
import urllib.request
import urllib.error
from abenext_engage.provider_test_policy import NoRedirect

def supported(connection):
    return connection.get("method")=="Voice API" and connection.get("provider") in ("Telnyx","Plivo")

def request_for(connection,values):
    if not supported(connection) or values["auth"]!="credential":
        raise ValueError("Supported API credentials required")
    provider=connection["provider"]
    account=values["account"]
    secret=values["secret"]
    if not re.fullmatch(r"[!-~]{8,1200}",secret):
        raise ValueError("Invalid API credential format")
    # Never route to the draft's arbitrary URL, or silently use a conflicting URL.
    endpoint=connection.get("endpoint","").rstrip("/")
    if provider=="Telnyx":
        if endpoint not in ("","https://api.telnyx.com","https://api.telnyx.com/v2") or not re.fullmatch(r"[0-9]{1,32}",account):
            raise ValueError("Telnyx Voice API application ID and official origin required")
        url="https://api.telnyx.com/v2/call_control_applications/"+account
        auth="Bearer "+secret
    else:
        if endpoint not in ("","https://api.plivo.com","https://api.plivo.com/v1") or not re.fullmatch(r"[A-Za-z0-9]{8,64}",account):
            raise ValueError("Plivo Auth ID and official origin required")
        url="https://api.plivo.com/v1/Account/"+account+"/"
        auth="Basic "+base64.b64encode((account+":"+secret).encode("ascii")).decode("ascii")
    return urllib.request.Request(url,headers={"Authorization":auth,"Accept":"application/json","Accept-Encoding":"identity"},method="GET")

def verify_read(connection,values,opener=None):
    def result(ok,reason):return {"verified":ok,"reason":reason}
    try:
        request=request_for(connection,values)
    except (ValueError,KeyError,TypeError,AttributeError):
        return result(False,"Unsupported or invalid provider settings; check account ID, key and official endpoint")
    if opener is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(request,timeout=10) as response:
            raw=response.read(262145)
            if response.status!=200 or len(raw)>262144:
                return result(False,"Unexpected provider response")
            payload=json.loads(raw)
            if connection["provider"]=="Telnyx":
                data=payload.get("data")
                if not isinstance(data,dict) or data.get("id")!=values["account"] or data.get("active") is not True:
                    return result(False,"Active Voice API application not confirmed")
                label="Active Voice API application metadata"
            else:
                if payload.get("auth_id")!=values["account"]:
                    return result(False,"Account identity not confirmed")
                label="Account metadata"
            return result(True,label+" verified; phone number, media and calling capability not tested")
    except urllib.error.HTTPError as exc:
        code=exc.code
        exc.close()
        return result(False,{401:"Authentication rejected",403:"Permission or credential scope rejected",404:"Account or application not found",429:"Rate limited"}.get(code,"Provider request unsuccessful"))
    except (OSError,ValueError,TypeError,AttributeError):
        return result(False,"Provider connection or response failed")
