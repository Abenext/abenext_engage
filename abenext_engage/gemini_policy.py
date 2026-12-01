"""Fixed-origin Gemini model metadata verification; never generates content."""
import json
import re
import ssl
import urllib.error
import urllib.request

MODELS=("gemini-3.8-live","gemini-live-2.5-flash-native-audio","gemini-3.1-flash-live-preview")
VOICES=("Kore","Puck","Aoede","Charon","Zephyr")
SAVE_CONFIRM="AUTHORIZE_GEMINI_KEY_STORAGE"
VERIFY_CONFIRM="AUTHORIZE_GEMINI_MODEL_READ"

def validate_key(key):
    if isinstance(key,str):
        key=key.strip()
    if not isinstance(key,str) or not re.fullmatch(r"(?:AQ\.[A-Za-z0-9_-]{16,2048}|[A-Za-z0-9_-]{20,512})",key):
        raise ValueError("Invalid API key format")
    return key

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def model_read(key,model,opener=None):
    key=validate_key(key)
    if model not in MODELS:
        raise ValueError("Unsupported model selection")
    if opener is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    request=urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/"+model,
        headers={"x-goog-api-key":key,"Accept":"application/json","Accept-Encoding":"identity"},method="GET")
    def failed(reason):
        return {"verified":False,"state":"Unverified","reason":reason}
    try:
        with opener.open(request,timeout=10) as response:
            raw=response.read(65537)
            if response.status!=200 or len(raw)>65536:
                return failed("Unexpected model metadata response")
            data=json.loads(raw)
            if not isinstance(data,dict) or data.get("name")!="models/"+model:
                return failed("Selected model identity not confirmed")
            return {"verified":True,"state":"Model access verified",
                    "reason":"Google model metadata returned; audio session, voice and billing not tested"}
    except urllib.error.HTTPError as exc:
        code=exc.code
        exc.close()
        return failed({400:"Check API key and model",401:"Authentication rejected",403:"Account or model access rejected",404:"Model unavailable for this API version or account",429:"Quota or rate limit reached"}.get(code,"Provider request unsuccessful"))
    except (OSError,ValueError,TypeError):
        return failed("Provider connection or response failed")
