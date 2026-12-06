"""Official Azure Speech adapter for bounded, explicitly authorized review audio."""
import hashlib
import io
import re
import wave
from urllib.request import Request,build_opener,ProxyHandler,HTTPRedirectHandler
from xml.etree.ElementTree import Element,SubElement,tostring
from abenext_engage.announcement_manager_policy import validate,ROLES
from abenext_engage.transfer_media import wav_frames

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def credentials(region,key):
    if not isinstance(region,str) or not re.fullmatch(r"[a-z][a-z0-9]{1,39}",region):
        raise ValueError("Azure resource region required")
    if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,256}",key):
        raise ValueError("Azure Speech resource key required")
    return {"region":region,"key":key}

def build_request(settings,role,region,key):
    c=credentials(region,key)
    s=validate(settings)
    if s["provider"]!="Microsoft Azure" or role not in ROLES:
        raise ValueError("Select Azure and an exact saved announcement")
    locale=s["locale"]
    # Azure adapter uses an explicit locale and standard neural voice name.
    if not re.fullmatch(r"[a-z]{2,3}-(?:[A-Z][a-z]{3}-)?[A-Z]{2}",locale):
        raise ValueError("Explicit Azure voice locale required")
    voice=s["voice"]
    if not re.fullmatch(re.escape(locale)+r"-[A-Za-z0-9]{1,80}Neural",voice):
        raise ValueError("Exact matching Azure neural voice name required")
    root=Element("speak",{"version":"1.0","xmlns":"http://www.w3.org/2001/10/synthesis","xml:lang":locale})
    SubElement(root,"voice",{"name":voice}).text=s["scripts"][role]
    return Request("https://"+c["region"]+".tts.speech.microsoft.com/cognitiveservices/v1",
        data=tostring(root,encoding="utf-8"),method="POST",headers={
        "Ocp-Apim-Subscription-Key":c["key"],"Content-Type":"application/ssml+xml",
        "X-Microsoft-OutputFormat":"riff-8khz-16bit-mono-pcm","User-Agent":"AbenextEngageReview"})

def synthesize(settings,role,region,key,*,opener=None):
    request=build_request(settings,role,region,key)
    client=opener if opener is not None else build_opener(ProxyHandler({}),NoRedirect())
    with client.open(request,timeout=12) as response:
        if response.status!=200:raise ValueError("Speech request not confirmed")
        raw=response.read(330001)
    digest=hashlib.sha256(raw).hexdigest()
    wav_frames(raw,digest)
    with wave.open(io.BytesIO(raw),"rb") as w:seconds=w.getnframes()/8000
    return {"sha256":digest,"seconds":seconds,"audio":raw,"approved":False}
