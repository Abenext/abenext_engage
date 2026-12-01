"""Separate account profiles; fixed-origin metadata reads, no runtime routing."""
import json
import re
import ssl
import urllib.request
import urllib.error
from urllib.parse import urlsplit
from abenext_engage.gemini_policy import NoRedirect

PROFILES={"OpenAI":("openai",False,True),"Anthropic Claude":("anthropic",False,True),
          "Azure OpenAI":("azure",True,True),"Deepgram":("deepgram",False,True),
          "ElevenLabs":("elevenlabs",False,True),"Ollama":("ollama",True,False),
          "Custom AI Provider":("custom",True,False)}
READS={"OpenAI":("https://api.openai.com/v1/models","Authorization","Bearer ","data"),
       "Anthropic Claude":("https://api.anthropic.com/v1/models","x-api-key","","data"),
       "Deepgram":("https://api.deepgram.com/v1/projects","Authorization","Token ","projects"),
       "ElevenLabs":("https://api.elevenlabs.io/v1/models","xi-api-key","",None)}

def validate(provider,values):
    if provider not in PROFILES or not isinstance(values,dict) or set(values)!={"key","endpoint","model","voice"}:
        raise ValueError("Invalid profile fields")
    clean={}
    for name,limit in (("key",1024),("endpoint",240),("model",120),("voice",120)):
        value=values[name]
        if not isinstance(value,str) or len(value)>limit or any(ord(c)<32 or ord(c)>126 for c in value):
            raise ValueError("Invalid profile field")
        clean[name]=value.strip()
    _,endpoint_needed,key_needed=PROFILES[provider]
    if key_needed and not clean["key"]:
        raise ValueError("API key required")
    if clean["key"] and not re.fullmatch(r"[!-~]{8,1024}",clean["key"]):
        raise ValueError("Invalid API key format")
    if endpoint_needed:
        url=urlsplit(clean["endpoint"])
        if url.scheme not in ("http","https") or not url.hostname or url.username or url.password or url.query or url.fragment:
            raise ValueError("Enter endpoint without credentials, query or fragment")
        if provider=="Azure OpenAI" and (url.scheme!="https" or not url.hostname.endswith(".openai.azure.com")):
            raise ValueError("Enter Azure OpenAI HTTPS resource endpoint")
    elif clean["endpoint"]:
        raise ValueError("Provider uses a fixed API endpoint")
    if not clean["model"]:
        raise ValueError("Enter model or deployment identifier")
    return clean

def read_account(provider,key,opener=None):
    if provider not in READS:
        return {"verified":False,"state":"Verification pending","reason":"Endpoint-specific adapter not implemented"}
    url,header,prefix,field=READS[provider]
    if not isinstance(key,str) or not re.fullmatch(r"[!-~]{8,1024}",key):
        raise ValueError("Invalid API key format")
    headers={header:prefix+key,"Accept":"application/json","Accept-Encoding":"identity"}
    if provider=="Anthropic Claude":
        headers["anthropic-version"]="2023-06-01"
    request=urllib.request.Request(url,headers=headers,method="GET")
    if opener is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    def fail(reason):
        return {"verified":False,"state":"Unverified","reason":reason}
    try:
        with opener.open(request,timeout=10) as response:
            raw=response.read(262145)
            if response.status!=200 or len(raw)>262144:
                return fail("Unexpected provider response")
            data=json.loads(raw)
            items=data if field is None else data.get(field) if isinstance(data,dict) else None
            if not isinstance(items,list):
                return fail("Unexpected account metadata")
            return {"verified":True,"state":"Account metadata access verified","reason":"Read-only response; selected model, voice, billing and live runtime not verified"}
    except urllib.error.HTTPError as exc:
        code=exc.code
        exc.close()
        return fail({401:"Authentication rejected",403:"Permission or key scope rejected",429:"Rate limit reached"}.get(code,"Provider request unsuccessful"))
    except (OSError,ValueError,TypeError):
        return fail("Provider connection or response failed")
