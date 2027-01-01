"""One bounded text answer from Gemini for the website chat. Fixed Google origin.
The only function searches the company's own website, on this server."""
import json
import ssl
import urllib.error
import urllib.request
from abenext_engage.gemini_policy import NoRedirect,validate_key
from abenext_engage.usage_policy import gemini_token_pair


# Google closed gemini-2.5-flash in December 2026. The second is cheaper, faster and has its own limits.
MODELS=("gemini-3.8-flash","gemini-3.5-flash-lite")
THINKING={"gemini-3.8-flash":{"thinkingLevel":"MEDIUM"}} # the other one thinks as little as it can by itself
ROUNDS=3 # searches before the answer must come


def both(first,second):
    return {k:first[k]+second[k] for k in first} if first and second and set(first)==set(second) else None


def ask(key,system,talk,opener=None,search=None):
    """talk: [("user"|"model", text)], the visitor's question last. search(query) gives website passages."""
    if opener is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    from abenext_engage.gemini_site_call import functions
    from abenext_engage.site_chat_policy import LOOKUP
    contents=[{"role":role,"parts":[{"text":text}]} for role,text in talk];usage=None;models=list(MODELS);turn=0
    while models:
        model=models[0]
        body={"systemInstruction":{"parts":[{"text":system}]},"contents":contents,"generationConfig":{"maxOutputTokens":4096,**({"thinkingConfig":THINKING[model]} if model in THINKING else {})}}
        if search:body.update(tools=[{"functionDeclarations":functions("",True,False)}],toolConfig={"functionCallingConfig":{"mode":"AUTO" if turn<ROUNDS else "NONE"}})
        body=json.dumps(body,ensure_ascii=False).encode()
        request=urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent",data=body,method="POST",
            headers={"x-goog-api-key":validate_key(key),"Content-Type":"application/json","Accept-Encoding":"identity"})
        try:
            with opener.open(request,timeout=25) as response:data=json.loads(response.read(262144))
        except urllib.error.HTTPError as exc:
            # Retired, not open to this account, out of its limit or overloaded: the next model may still answer.
            if exc.code in (400,403,404,429,500,503) and len(models)>1 and not turn:
                models.pop(0);continue
            raise
        except (TimeoutError,urllib.error.URLError):
            if len(models)>1 and not turn:
                models.pop(0);continue
            raise
        first=(data.get("candidates") or [{}])[0]
        now=gemini_token_pair(data.get("usageMetadata"));usage=both(usage,now) if turn else now
        calls=[p["functionCall"] for p in (first.get("content") or {}).get("parts",[]) if isinstance(p.get("functionCall"),dict)]
        if calls and search and turn<ROUNDS:
            # The model's own turn goes back unchanged: it can carry a signature that Google checks.
            contents.append(first["content"]);turn+=1
            contents.append({"role":"user","parts":[{"functionResponse":{"name":str(c.get("name")),**({"id":c["id"]} if c.get("id") else {}),
                "response":{"results":search(str((c.get("args") or {}).get("query") or "")) if c.get("name")==LOOKUP else []}}} for c in calls[:4]]})
            continue
        text="".join(p.get("text","") for p in (first.get("content") or {}).get("parts",[]) if not p.get("thought")).replace("\x00","").strip()
        if not text or first.get("finishReason") not in ("STOP","MAX_TOKENS"):raise ValueError("No answer")
        return {"verified":True,"answer":text[:2000],"model":model,"usage":usage}
    raise ValueError("No model available")
