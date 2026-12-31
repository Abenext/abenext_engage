"""One bounded text answer from Gemini for the website chat. Fixed Google origin, no tools."""
import json
import ssl
import urllib.error
import urllib.request
from abenext_engage.gemini_policy import NoRedirect,validate_key
from abenext_engage.gemini_review_policy import MODELS
from abenext_engage.usage_policy import gemini_token_pair


def ask(key,system,talk,opener=None):
    """talk: [("user"|"model", text)], the visitor's question last."""
    if opener is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    body=json.dumps({"systemInstruction":{"parts":[{"text":system}]},"contents":[{"role":role,"parts":[{"text":text}]} for role,text in talk],
                     "generationConfig":{"maxOutputTokens":2048,"temperature":0.4}},ensure_ascii=False).encode()
    for model in MODELS:
        request=urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent",data=body,method="POST",
            headers={"x-goog-api-key":validate_key(key),"Content-Type":"application/json","Accept-Encoding":"identity"})
        try:
            with opener.open(request,timeout=20) as response:data=json.loads(response.read(262144))
        except urllib.error.HTTPError as exc:
            if exc.code==404 and model!=MODELS[-1]:continue # that model is retired
            raise
        first=(data.get("candidates") or [{}])[0]
        text="".join(p.get("text","") for p in (first.get("content") or {}).get("parts",[]) if not p.get("thought")).replace("\x00","").strip()
        if not text or first.get("finishReason") not in ("STOP","MAX_TOKENS"):raise ValueError("No answer")
        return {"verified":True,"answer":text[:2000],"model":model,"usage":gemini_token_pair(data.get("usageMetadata"))}
    raise ValueError("No model available")
