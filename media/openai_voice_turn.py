"""Bounded OpenAI Realtime microphone turn, no tools or phone actions."""
import asyncio
import base64
import json
import struct
import sys
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.ai_policy import validate_key,validate_settings
from abenext_engage.voice_preview_policy import MAX_PCM,session_event,confirmed,wav_base64

def resample(pcm):
    """16 kHz mono PCM16 to 24 kHz by linear interpolation."""
    if not 3200<=len(pcm)<=256000 or len(pcm)%2:
        raise ValueError("Invalid input audio")
    samples=struct.unpack("<"+"h"*(len(pcm)//2),pcm)
    out=[]
    for i in range(len(samples)*3//2):
        n,r=divmod(i*2,3)
        out.append((samples[n]*(3-r)+samples[min(n+1,len(samples)-1)]*r)//3)
    return struct.pack("<"+"h"*len(out),*out)

async def dialogue(ws,p,settings):
    event=session_event(settings)
    azure=p.get("provider")=="Azure OpenAI"
    session=event["session"]
    session["instructions"]="Administrator fictional voice preview. No tools or customer data. Answer briefly in "+p["language"]+". Agent greeting: "+p["greeting"]+"\nAgent instructions: "+p["instructions"]
    session["audio"]["input"]["transcription"]={"model":"gpt-4o-mini-transcribe"}
    await ws.send(json.dumps(event))
    for _ in range(32):
        e=json.loads(await ws.recv())
        if e.get("type")=="error":raise ValueError("Setup rejected")
        if e.get("type")=="session.updated":
            if azure:
                from abenext_engage.azure_realtime_policy import confirmed_session
                match=confirmed_session(e,settings["voice"])
            else:
                match=confirmed(e,settings)
            if not match:raise ValueError("Session mismatch")
            break
    else:raise ValueError("Setup not confirmed")
    pcm=resample(base64.b64decode(p["audio"],validate=True))
    for i in range(0,len(pcm),9600):
        await ws.send(json.dumps({"type":"input_audio_buffer.append","audio":base64.b64encode(pcm[i:i+9600]).decode("ascii")}))
    await ws.send(json.dumps({"type":"input_audio_buffer.commit"}))
    await ws.send(json.dumps({"type":"response.create"}))
    output=bytearray()
    inp=out=""
    rid=None
    item=None
    done=False
    transcript_done=False
    for _ in range(2048):
        try:
            raw=await asyncio.wait_for(ws.recv(),2 if done else 25)
        except asyncio.TimeoutError:
            if done:break
            raise
        e=json.loads(raw)
        kind=e.get("type")
        if kind=="error":raise ValueError("Provider rejected request")
        if kind=="input_audio_buffer.committed":
            item=e.get("item_id")
        elif kind=="conversation.item.input_audio_transcription.completed" and item and e.get("item_id")==item:
            inp=str(e.get("transcript",""))[:4000]
            transcript_done=True
        elif kind=="conversation.item.input_audio_transcription.failed" and item and e.get("item_id")==item:
            transcript_done=True
        elif kind=="response.created":
            if rid is not None:raise ValueError("Unexpected response")
            rid=e["response"]["id"]
        elif kind=="response.output_audio.delta":
            if not rid or e.get("response_id")!=rid:raise ValueError("Unexpected audio")
            chunk=base64.b64decode(e["delta"],validate=True)
            if len(output)+len(chunk)>MAX_PCM:raise ValueError("Output limit")
            output.extend(chunk)
        elif kind=="response.output_audio_transcript.done" and rid and e.get("response_id")==rid:
            out=str(e.get("transcript",""))[:4000]
        elif kind=="response.done":
            if not rid or e["response"].get("id")!=rid or e["response"].get("status")!="completed":
                raise ValueError("Incomplete response")
            done=True
        if done and transcript_done:break
    if not done:raise ValueError("Incomplete response")
    return {"verified":True,"audio":wav_base64(bytes(output)),"input_text":inp,"output_text":out}

async def run(p):
    from websockets.asyncio.client import connect
    class FixedOrigin(connect):
        def process_redirect(self,exc):return exc
    if p.get("provider")=="Azure OpenAI":
        from abenext_engage.azure_realtime_policy import connection
        url,headers=connection(p["endpoint"],p["model"],p["voice"],p["key"])
        settings=validate_settings({"ai_provider":"OpenAI","realtime_model":"gpt-realtime","voice":p["voice"]})
    else:
        settings=validate_settings({"ai_provider":"OpenAI","realtime_model":p["model"],"voice":p["voice"]})
        url="wss://api.openai.com/v1/realtime?"+urlencode({"model":p["model"]})
        headers={"Authorization":"Bearer "+validate_key(p["key"])}
    async with asyncio.timeout(35):
        async with FixedOrigin(url,additional_headers=headers,proxy=None,open_timeout=10,close_timeout=3,max_size=262144) as ws:
            return await dialogue(ws,p,settings)

if __name__=="__main__":
    try:
        raw=sys.stdin.buffer.read(400001)
        if len(raw)>400000:raise ValueError("Payload limit")
        result=asyncio.run(run(json.loads(raw)))
    except Exception:result={"verified":False}
    print(json.dumps(result))
