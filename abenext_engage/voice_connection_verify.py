"""Read-only voice provider adapter registry. Never dial, mutate or follow redirects."""
import base64
import json
import re
import ssl
import urllib.request
import urllib.error
from xml.etree import ElementTree
from abenext_engage.provider_test_policy import NoRedirect

PROVIDERS=("Telnyx","Plivo","Vonage","Bandwidth","SignalWire","DIDWW")
UUID=r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"

def basic(account,secret):
    return "Basic "+base64.b64encode((account+":"+secret).encode("ascii")).decode("ascii")

def supported(connection):
    return connection.get("method")=="Voice API" and connection.get("provider") in PROVIDERS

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
    elif provider=="Plivo":
        if endpoint not in ("","https://api.plivo.com","https://api.plivo.com/v1") or not re.fullmatch(r"[A-Za-z0-9]{8,64}",account):
            raise ValueError("Plivo Auth ID and official origin required")
        url="https://api.plivo.com/v1/Account/"+account+"/"
        auth="Basic "+base64.b64encode((account+":"+secret).encode("ascii")).decode("ascii")
    elif provider=="Vonage":
        app=values.get("extra","")
        if endpoint not in ("","https://api.nexmo.com","https://api.nexmo.com/v2") or not re.fullmatch(r"[A-Za-z0-9]{4,64}",account) or not re.fullmatch(UUID,app):
            raise ValueError("Vonage API key and application ID required")
        url="https://api.nexmo.com/v2/applications/"+app
        auth=basic(account,secret)
    elif provider=="Bandwidth":
        app=values.get("extra","")
        if endpoint not in ("","https://api.bandwidth.com","https://api.bandwidth.com/api") or not re.fullmatch(r"[0-9]{1,32}",account) or not re.fullmatch(UUID,app):
            raise ValueError("Bandwidth account and application ID required")
        url="https://api.bandwidth.com/api/accounts/"+account+"/applications/"+app
        auth="Bearer "+secret
    elif provider=="SignalWire":
        if not re.fullmatch(r"https://[a-z0-9][a-z0-9-]{0,62}\\.signalwire\\.com",endpoint) or not re.fullmatch(UUID,account):
            raise ValueError("SignalWire space origin and project ID required")
        url=endpoint+"/api/laml/2010-04-01/Accounts/"+account
        auth=basic(account,secret)
    elif provider=="DIDWW":
        if endpoint not in ("","https://api.didww.com","https://api.didww.com/v3"):
            raise ValueError("DIDWW official origin required")
        url="https://api.didww.com/v3/balance"
        return urllib.request.Request(url,headers={"Api-Key":secret,"Accept":"application/vnd.api+json","Accept-Encoding":"identity"},method="GET")
    else:
        raise ValueError("Unsupported provider")
    return urllib.request.Request(url,headers={"Authorization":auth,"Accept":"application/xml" if provider=="Bandwidth" else "application/json","Accept-Encoding":"identity"},method="GET")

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
            provider=connection["provider"]
            if provider=="Bandwidth":
                # Reject XML DTD/entities before parsing bounded provider data.
                if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper() or b"\x00" in raw:
                    return result(False,"Unexpected XML content")
                root=ElementTree.fromstring(raw)
                app=root.find("./Application")
                if app is None or app.findtext("ApplicationId")!=values.get("extra") or app.findtext("ServiceType")!="Voice-V2":
                    return result(False,"Voice application identity not confirmed")
                return result(True,"Voice application metadata verified; calling not tested")
            payload=json.loads(raw)
            if provider=="Telnyx":
                data=payload.get("data")
                if not isinstance(data,dict) or data.get("id")!=values["account"] or data.get("active") is not True:
                    return result(False,"Active Voice API application not confirmed")
                label="Active Voice API application metadata"
            elif provider=="Plivo":
                if payload.get("auth_id")!=values["account"]:
                    return result(False,"Account identity not confirmed")
                label="Account metadata"
            elif provider=="Vonage":
                if payload.get("id")!=values.get("extra") or not isinstance(payload.get("capabilities"),dict) or "voice" not in payload["capabilities"]:
                    return result(False,"Voice application identity not confirmed")
                label="Voice application metadata"
            elif provider=="SignalWire":
                if payload.get("sid")!=values["account"] or payload.get("status")!="active":
                    return result(False,"Active project identity not confirmed")
                label="Active project metadata"
            elif provider=="DIDWW":
                data=payload.get("data")
                if not isinstance(data,dict) or data.get("type")!="balances" or not isinstance(data.get("attributes"),dict):
                    return result(False,"Account balance resource not confirmed")
                label="Account balance endpoint access"
            else:
                return result(False,"Unsupported provider")
            return result(True,label+" verified; phone number, media and calling capability not tested")
    except urllib.error.HTTPError as exc:
        code=exc.code
        exc.close()
        return result(False,{401:"Authentication rejected",403:"Permission or credential scope rejected",404:"Account or application not found",429:"Rate limited"}.get(code,"Provider request unsuccessful"))
    except (OSError,ValueError,TypeError,AttributeError,ElementTree.ParseError):
        return result(False,"Provider connection or response failed")
