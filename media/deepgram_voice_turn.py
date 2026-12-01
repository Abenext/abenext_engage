"""One bounded Deepgram Voice Agent microphone turn."""
import asyncio
import base64
import json
import re
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.deepgram_turn_policy import settings
from abenext_engage.voice_preview_policy import MAX_PCM,wav_base64

async def dialogue(ws,p,pcm):
    welcome=json.loads(await ws.recv())
    if welcome.get("type")!="Welcome":
        raise ValueError("Welcome missing")
    await ws.send(json.dumps(settings(p)))
    for _ in range(32):
        event=json.loads(await ws.recv())
        if event.get("type")=="Error":
            raise ValueError("Settings rejected")
        if event.get("type")=="SettingsApplied":
            break
    else:
        raise ValueError("Settings not confirmed")
    async def transmit():
        # Pace recorded audio at its original sample rate and provide end-of-turn silence.
        data=pcm+b"\0"*48000
        for i in range(0,len(data),3200):
            chunk=data[i:i+3200]
            await ws.send(chunk)
            await asyncio.sleep(len(chunk)/32000)
    sender=asyncio.create_task(transmit())
    output=bytearray()
    inp,out="",""
    try:
        for _ in range(2048):
            if sender.done():
                sender.result()
            raw=await ws.recv()
            if isinstance(raw,bytes):
                if not inp or not raw or len(raw)%2 or len(output)+len(raw)>MAX_PCM:
                    raise ValueError("Unexpected or oversized audio")
                output.extend(raw)
                continue
            event=json.loads(raw)
            kind=event.get("type")
            if kind in ("Error","FunctionCallRequest"):
                raise ValueError("Provider request rejected")
            if kind=="ConversationText":
                content=event.get("content","")
                if not isinstance(content,str):
                    raise ValueError("Invalid transcript")
                if event.get("role")=="user":
                    inp=(inp+" "+content).strip()[:4000]
                elif event.get("role")=="assistant":
                    out=(out+" "+content).strip()[:4000]
            if kind=="AgentAudioDone":
                if not inp or not out or not output:
                    raise ValueError("Incomplete response")
                return {"verified":True,"audio":wav_base64(bytes(output)),"input_text":inp,"output_text":out}
        raise ValueError("Response limit")
    finally:
        sender.cancel()
        await asyncio.gather(sender,return_exceptions=True)

async def run(p):
    from websockets.asyncio.client import connect
    class FixedOrigin(connect):
        def process_redirect(self,exc):return exc
    key=p["key"]
    if not isinstance(key,str) or not re.fullmatch(r"[!-~]{8,1024}",key):
        raise ValueError("Invalid key")
    settings(p)
    pcm=base64.b64decode(p["audio"],validate=True)
    if not 3200<=len(pcm)<=256000 or len(pcm)%2:
        raise ValueError("Invalid audio")
    async with asyncio.timeout(35):
        async with FixedOrigin("wss://agent.deepgram.com/v1/agent/converse",additional_headers={"Authorization":"Token "+key},proxy=None,open_timeout=10,close_timeout=3,max_size=262144) as ws:
            return await dialogue(ws,p,pcm)

if __name__=="__main__":
    try:
        raw=sys.stdin.buffer.read(400001)
        if len(raw)>400000:raise ValueError("Payload limit")
        result=asyncio.run(run(json.loads(raw)))
    except Exception:result={"verified":False}
    print(json.dumps(result))
