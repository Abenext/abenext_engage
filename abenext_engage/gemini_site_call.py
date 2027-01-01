"""A single-use token for one voice call from a website. Fixed Google origin.

The whole setup (model, voice, instructions, no tools) is inside the token and no field mask is
set, so Google ignores any setup that a browser sends. Without that a visitor could use the
owner's account for anything. The token stops by itself after the call's longest time.
"""
import datetime as dt
import json
import re
import ssl
import urllib.request
from abenext_engage.gemini_policy import MODELS,VOICES,NoRedirect,validate_key

URL="https://generativelanguage.googleapis.com/v1beta/auth_tokens"


def prepare(model,voice,system):
    if model not in MODELS or voice not in VOICES or not isinstance(system,str) or not system:raise ValueError("Unsupported call setup")
    return {"model":"models/"+model,"generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":voice}}}},
            "systemInstruction":{"parts":[{"text":system}]},"inputAudioTranscription":{},"outputAudioTranscription":{},
            "realtimeInputConfig":{"automaticActivityDetection":{"startOfSpeechSensitivity":"START_SENSITIVITY_LOW","prefixPaddingMs":200,"silenceDurationMs":700}}}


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
