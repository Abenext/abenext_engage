"""One bounded text answer from Gemini for the website chat. Fixed Google origin.
Its functions run on this server: a search of the company's own website, and meeting requests."""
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


def send(opener,key,model,body):
    request=urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent",data=json.dumps(body,ensure_ascii=False).encode(),method="POST",
        headers={"x-goog-api-key":validate_key(key),"Content-Type":"application/json","Accept-Encoding":"identity"})
    with opener.open(request,timeout=25) as response:return json.loads(response.read(2097152))


def direct():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))


def ask(key,system,talk,opener=None,search=None,web=False,quality="smart",meet=None):
    """talk: [("user"|"model", text)], the visitor's question last. search(query) gives website passages.
    web: Google Search as well. A free Gemini account does not have it, so the same model is then asked without."""
    opener=opener or direct()
    from abenext_engage.gemini_site_call import functions
    from abenext_engage.meeting_policy import MEETING
    from abenext_engage.site_chat_policy import LOOKUP
    contents=[{"role":role,"parts":[{"text":text}]} for role,text in talk];usage=None;turn=0;looked=[]
    # "saver": the small model answers and the big one only steps in when it cannot.
    order=MODELS[::-1] if quality=="saver" else MODELS
    ways=([(order[0],True)] if web else [])+[(m,False) for m in order]
    while ways:
        model,online=ways[0]
        body={"systemInstruction":{"parts":[{"text":system}]},"contents":contents,"generationConfig":{"maxOutputTokens":4096,**({"thinkingConfig":THINKING[model]} if model in THINKING else {})}}
        own=[{"functionDeclarations":functions("",bool(search),False,bool(meet))}] if search or meet else []
        if online:
            body["tools"]=[{"googleSearch":{}}]+own
            # Google's rule for its search together with a function.
            if own:body["toolConfig"]={"includeServerSideToolInvocations":True,"functionCallingConfig":{"mode":"VALIDATED"}}
        elif own:body.update(tools=own,toolConfig={"functionCallingConfig":{"mode":"AUTO" if turn<ROUNDS else "NONE"}})
        try:data=send(opener,key,model,body)
        except urllib.error.HTTPError as exc:
            # Retired, not open to this account, out of its limit or overloaded: the next way may still answer.
            if exc.code in (400,403,404,429,500,503) and len(ways)>1 and not turn:
                ways.pop(0);continue
            raise
        except (TimeoutError,urllib.error.URLError):
            if len(ways)>1 and not turn:
                # Another try of a slow model would keep the visitor waiting.
                ways=[w for w in ways if w[0]!=model] or ways[1:];continue
            raise
        first=(data.get("candidates") or [{}])[0]
        looked+=[q for q in (first.get("groundingMetadata") or {}).get("webSearchQueries") or [] if isinstance(q,str)]
        now=gemini_token_pair(data.get("usageMetadata"));usage=both(usage,now) if turn else now
        calls=[p["functionCall"] for p in (first.get("content") or {}).get("parts",[]) if isinstance(p.get("functionCall"),dict)]
        if calls and own and turn<ROUNDS:
            # The model's own turn goes back unchanged: it can carry a signature that Google checks.
            contents.append(first["content"]);turn+=1
            contents.append({"role":"user","parts":[{"functionResponse":{"name":str(c.get("name")),**({"id":c["id"]} if c.get("id") else {}),
                "response":{**(meet(c.get("args") if isinstance(c.get("args"),dict) else {}) if meet and c.get("name")==MEETING else {"results":search(str((c.get("args") or {}).get("query") or "")) if search and c.get("name")==LOOKUP else []}),**({"note":"This was the last search. Answer now."} if turn==ROUNDS and c.get("name")!=MEETING else {})}}} for c in calls[:4]]})
            continue
        text="".join(p.get("text","") for p in (first.get("content") or {}).get("parts",[]) if not p.get("thought")).replace("\x00","").strip()
        if not text or first.get("finishReason") not in ("STOP","MAX_TOKENS"):raise ValueError("No answer")
        return {"verified":True,"answer":text[:2000],"model":model,"usage":usage,"looked":list(dict.fromkeys(looked))[:3]}
    raise ValueError("No model available")


def write(key,system,text,opener=None):
    """One JSON object made from a longer text, for the owner's draft."""
    opener=opener or direct()
    for model in MODELS:
        try:data=send(opener,key,model,{"systemInstruction":{"parts":[{"text":system}]},"contents":[{"role":"user","parts":[{"text":text}]}],
                                      "generationConfig":{"maxOutputTokens":8192,"responseMimeType":"application/json",**({"thinkingConfig":{"thinkingLevel":"LOW"}} if model in THINKING else {})}})
        except (urllib.error.HTTPError,TimeoutError,urllib.error.URLError) as exc:
            if getattr(exc,"code",404) in (400,403,404,429,500,503) and model!=MODELS[-1]:continue
            raise
        first=(data.get("candidates") or [{}])[0]
        answer="".join(p.get("text","") for p in (first.get("content") or {}).get("parts",[]) if not p.get("thought"))
        if not answer:raise ValueError("No draft")
        return {"verified":True,"answer":answer,"usage":gemini_token_pair(data.get("usageMetadata"))}
    raise ValueError("No model available")
