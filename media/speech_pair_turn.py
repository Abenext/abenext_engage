"""One bounded English turn via ElevenLabs STT/TTS and Claude Messages."""
import base64
import io
import json
import secrets
import ssl
import sys
import urllib.request
import wave
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.gemini_policy import NoRedirect
from abenext_engage.speech_pair_policy import validate_pair,validate_speech
from abenext_engage.local_gateway_policy import validate_gateway,chat_request,chat_result
from abenext_engage.voice_preview_policy import MAX_PCM,wav_base64

def post(opener,url,key_headers,body,content_type,limit):
    request=urllib.request.Request(url,data=body,headers={**key_headers,"Content-Type":content_type,"Accept-Encoding":"identity"},method="POST")
    with opener.open(request,timeout=10) as response:
        result=response.read(limit+1)
        if response.status!=200 or not result or len(result)>limit:
            raise ValueError("Unexpected provider response")
        return result

def multipart(pcm):
    wav=io.BytesIO()
    with wave.open(wav,"wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        out.writeframes(pcm)
    boundary="engage-"+secrets.token_hex(24)
    parts=[]
    for name,value in (("model_id","scribe_v2"),("language_code","en"),("diarize","false"),("webhook","false")):
        parts.append(("--"+boundary+"\r\nContent-Disposition: form-data; name=\""+name+"\"\r\n\r\n"+value+"\r\n").encode())
    parts.append(("--"+boundary+"\r\nContent-Disposition: form-data; name=\"file\"; filename=\"preview.wav\"\r\nContent-Type: audio/wav\r\n\r\n").encode()+wav.getvalue()+b"\r\n")
    parts.append(("--"+boundary+"--\r\n").encode())
    return b"".join(parts),"multipart/form-data; boundary="+boundary

def run(p,opener=None):
    speech={"key":p["speech_key"],"model":p["speech_model"],"voice":p["speech_voice"],"endpoint":""}
    provider=p.get("gateway_provider")
    if provider:
        pair=validate_speech(speech,p["language"])
        # The parent API confirms the exact site operator allowlist before spawning us.
        gateway=validate_gateway(provider,{"endpoint":p["gateway_origin"],"key":p["gateway_key"],"model":p["gateway_model"]},{provider:p["gateway_origin"]})
    else:
        pair=validate_pair({"key":p["claude_key"],"model":p["claude_model"],"endpoint":""},speech,p["language"])
    pcm=base64.b64decode(p["audio"],validate=True)
    if not 3200<=len(pcm)<=256000 or len(pcm)%2:
        raise ValueError("Invalid input")
    if opener is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    headers={"xi-api-key":pair["speech_key"]}
    body,ct=multipart(pcm)
    stt=json.loads(post(opener,"https://api.elevenlabs.io/v1/speech-to-text",headers,body,ct,262144))
    inp=stt["text"]
    if not isinstance(inp,str) or not inp.strip() or len(inp)>4000:
        raise ValueError("Transcript unavailable")
    system="Fictional administrator voice test. Answer briefly in English in one sentence. No tools or customer data. Saved greeting context: "+p["greeting"]+"\nSaved instructions: "+p["instructions"]
    if provider:
        url,auth,request=chat_request(gateway,system,inp)
        reply=json.loads(post(opener,url,auth,json.dumps(request).encode(),"application/json",131072))
        text=chat_result(provider,reply)
    else:
        request={"model":pair["claude_model"],"max_tokens":128,"system":system,"messages":[{"role":"user","content":inp}],"stream":False}
        reply=json.loads(post(opener,"https://api.anthropic.com/v1/messages",{"x-api-key":pair["claude_key"],"anthropic-version":"2023-06-01"},json.dumps(request).encode(),"application/json",131072))
        if reply.get("stop_reason") not in ("end_turn","max_tokens") or not isinstance(reply.get("content"),list):
            raise ValueError("Response incomplete")
        blocks=reply["content"]
        if not blocks or any(b.get("type")!="text" or not isinstance(b.get("text"),str) for b in blocks):
            raise ValueError("Unexpected response content")
        text=" ".join(b["text"] for b in blocks).strip()
    if not text or len(text)>1000:
        raise ValueError("Speech response limit")
    audio=post(opener,"https://api.elevenlabs.io/v1/text-to-speech/"+pair["speech_voice"]+"?output_format=pcm_24000",headers,json.dumps({"text":text,"model_id":pair["speech_model"]}).encode(),"application/json",MAX_PCM)
    return {"verified":True,"audio":wav_base64(audio),"input_text":inp,"output_text":text}

if __name__=="__main__":
    try:
        raw=sys.stdin.buffer.read(400001)
        if len(raw)>400000:
            raise ValueError("Payload limit")
        result=run(json.loads(raw))
    except Exception:
        result={"verified":False}
    print(json.dumps(result))
