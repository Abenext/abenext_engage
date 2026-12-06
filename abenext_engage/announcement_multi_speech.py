"""Official speech provider review adapters, no live routing."""
import hashlib,io,json,re,struct,wave
from urllib.request import Request,build_opener,ProxyHandler
from abenext_engage.announcement_synthesis import NoRedirect,synthesize as azure
from abenext_engage.announcement_manager_policy import validate,ROLES
from abenext_engage.transfer_media import wav_frames

PROVIDERS=("Microsoft Azure","OpenAI","ElevenLabs","Google Cloud","Amazon Polly")
OPENAI_VOICES=("alloy","ash","ballad","coral","echo","fable","nova","onyx","sage","shimmer","verse","marin","cedar")

def validate_key(key):
    if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,256}",key):
        raise ValueError("Dedicated speech key required")
    return key

def request_for(settings,role,key):
    s=validate(settings);key=validate_key(key)
    if role not in ROLES:raise ValueError("Exact saved role required")
    voice=s["voice"];text=s["scripts"][role]
    if s["provider"]=="OpenAI":
        if voice not in OPENAI_VOICES:raise ValueError("Select supported stock voice")
        url="https://api.openai.com/v1/audio/speech"
        headers={"Authorization":"Bearer "+key}
        payload={"model":"gpt-4o-mini-tts","voice":voice,"input":text,"response_format":"pcm"}
        rate=24000
    elif s["provider"]=="ElevenLabs":
        if not re.fullmatch(r"[A-Za-z0-9]{10,64}",voice):raise ValueError("Exact authorized voice ID required")
        language=s["locale"].split("-")[0]
        if len(language)!=2:raise ValueError("Two-letter model language required")
        url="https://api.elevenlabs.io/v1/text-to-speech/"+voice+"?output_format=pcm_16000"
        headers={"xi-api-key":key}
        payload={"model_id":"eleven_multilingual_v2","text":text,"language_code":language}
        rate=16000
    else:raise ValueError("No automatic adapter for selected provider")
    return Request(url,data=json.dumps(payload,ensure_ascii=False).encode(),
        headers={**headers,"Content-Type":"application/json"},method="POST"),rate

def pcm_to_wav(raw,rate):
    if rate not in (16000,24000) or not isinstance(raw,bytes) or not 2<=len(raw)<=rate*40 or len(raw)%2:
        raise ValueError("Invalid PCM or duration")
    factor=rate//8000
    samples=struct.unpack("<"+"h"*(len(raw)//2),raw)
    if len(samples)<factor:raise ValueError("Insufficient PCM")
    out=bytearray()
    for i in range(0,len(samples)-factor+1,factor):
        out.extend(struct.pack("<h",sum(samples[i:i+factor])//factor))
    file=io.BytesIO()
    with wave.open(file,"wb") as w:
        w.setparams((1,2,8000,0,"NONE","not compressed"));w.writeframes(out)
    return file.getvalue()

def generate(settings,role,credential,*,opener=None):
    if settings["provider"] in ("Google Cloud","Amazon Polly"):
        from abenext_engage.announcement_cloud_speech import generate as cloud
        return cloud(settings,role,credential)
    if settings["provider"]=="Microsoft Azure":
        return azure(settings,role,**credential,opener=opener)
    if not isinstance(credential,dict) or set(credential)!={"key"}:raise ValueError("Provider-specific key required")
    req,rate=request_for(settings,role,credential["key"])
    client=opener if opener is not None else build_opener(ProxyHandler({}),NoRedirect())
    with client.open(req,timeout=12) as response:
        if response.status!=200:raise ValueError("Speech request not confirmed")
        raw=response.read(rate*40+1)
        content_type=response.headers.get("Content-Type","").split(";")[0].strip().lower()
        if content_type not in ("application/octet-stream","audio/pcm","audio/raw","audio/l16","audio/x-pcm"):
            raise ValueError("Unexpected PCM response type")
    wav=pcm_to_wav(raw,rate);digest=hashlib.sha256(wav).hexdigest()
    wav_frames(wav,digest)
    with wave.open(io.BytesIO(wav),"rb") as w:seconds=w.getnframes()/8000
    return {"sha256":digest,"seconds":seconds,"audio":wav,"approved":False}
