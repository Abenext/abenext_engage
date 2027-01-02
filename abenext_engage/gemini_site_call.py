"""A single-use token for one voice call from a website. Fixed Google origin.

The whole setup (model, voice, instructions, functions) is inside the token and no field mask is
set, so Google ignores any setup that a browser sends. Without that a visitor could use the
owner's account for anything. The token stops by itself after the call's longest time.
"""
import datetime as dt
import json
import re
import ssl
import urllib.request
from abenext_engage.gemini_policy import MODELS,VOICES,NoRedirect,validate_key
from abenext_engage.site_chat_policy import CONTACT,LOOKUP

# Best first. The first needs a paid Gemini account; the agent's own model is always the last choice.
NEWEST=("gemini-live-1","gemini-4-live")
# These wait for a function's answer only when told to; older models always wait.
ASKED_TO_WAIT=(*NEWEST,"gemini-3.8-live")

URL="https://generativelanguage.googleapis.com/v1beta/auth_tokens"


def choices(own,web=False):
    """(model, with Google Search), best first. A free account has no Google Search."""
    plain=[m for m in NEWEST if m!=own]+[own]
    return [(m,True) for m in NEWEST]+[(m,False) for m in plain if m!=NEWEST[0]] if web else [(m,False) for m in plain]


def functions(model,pages,lead,meet=False):
    """The browser answers them: from this site's search and calendar, or with a form on the screen."""
    text=lambda about:{"type":"STRING","description":about}
    found=[]
    if pages:found.append({"name":LOOKUP,"description":"Searches the company's own website: products, prices, services, projects, help articles, policies and contact details. Returns passages.",
        "parameters":{"type":"OBJECT","properties":{"query":text("A few keywords in the language of the website, for example: Abenext AI price per month")},"required":["query"]}})
    if lead:found.append({"name":CONTACT,"description":"Shows a form for name and mobile number on the visitor's screen, filled with what the visitor already said. Call it only when the visitor wants to be contacted.",
        "parameters":{"type":"OBJECT","properties":{"name":text("The visitor's name, if said"),"phone":text("The visitor's number in digits, if said")}}})
    if meet:
        from abenext_engage.meeting_policy import declaration
        found.append(declaration())
    if model in ASKED_TO_WAIT:
        for one in found:one["behavior"]="BLOCKING"
    return found


def prepare(model,voice,system,pages=False,lead=False,web=False,meet=False):
    if model not in (*NEWEST,*MODELS) or voice not in VOICES or not isinstance(system,str) or not system:raise ValueError("Unsupported call setup")
    found=functions(model,pages,lead,meet)
    tools=([{"googleSearch":{}}] if web else [])+([{"functionDeclarations":found}] if found else [])
    return {"model":"models/"+model,"generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":voice}}}},
            "systemInstruction":{"parts":[{"text":system}]},"inputAudioTranscription":{},"outputAudioTranscription":{},
            "realtimeInputConfig":{"automaticActivityDetection":{"startOfSpeechSensitivity":"START_SENSITIVITY_LOW","prefixPaddingMs":200,"silenceDurationMs":600}},**({"tools":tools} if tools else {})}


def ticket(key,setup,seconds,opener=None,now=None):
    if type(seconds) is not int or not 60<=seconds<=540 or not setup.get("systemInstruction"):raise ValueError("Unsupported call setup")
    if opener is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    now=now or dt.datetime.now(dt.timezone.utc)
    stamp=lambda extra:(now+dt.timedelta(seconds=extra)).strftime("%Y-%m-%dT%H:%M:%SZ")
    body={"uses":1,"newSessionExpireTime":stamp(60),"expireTime":stamp(seconds+30),"bidiGenerateContentSetup":setup}
    request=urllib.request.Request(URL,data=json.dumps(body,ensure_ascii=False).encode(),method="POST",
        headers={"x-goog-api-key":validate_key(key),"Content-Type":"application/json","Accept-Encoding":"identity"})
    with opener.open(request,timeout=15) as response:data=json.loads(response.read(65536))
    name=data.get("name") if isinstance(data,dict) else None
    if not isinstance(name,str) or not re.fullmatch(r"auth_tokens/[A-Za-z0-9._~+/=-]{8,4096}",name):raise ValueError("No token")
    return {"verified":True,"token":name}
