"""One bounded Gemini audio turn, fixed provider origin."""
import asyncio
import base64
import json
import sys
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.gemini_policy import validate_key, MODELS, VOICES
from abenext_engage.voice_preview_policy import MAX_PCM,wav_base64

class StageTimeout(TimeoutError):
    def __init__(self,stage):
        self.stage=stage

def audio_events(pcm):
    """One manually bounded prerecorded utterance; no automatic VAD."""
    yield {"realtimeInput":{"activityStart":{}}}
    for i in range(0,len(pcm),3200):
        yield {"realtimeInput":{"audio":{"mimeType":"audio/pcm;rate=16000","data":base64.b64encode(pcm[i:i+3200]).decode("ascii")}}}
    yield {"realtimeInput":{"activityEnd":{}}}

async def receive(ws,stage,seconds):
    try:
        return json.loads(await asyncio.wait_for(ws.recv(),seconds))
    except TimeoutError:
        raise StageTimeout(stage) from None

async def run(p):
    from websockets.asyncio.client import connect
    class FixedOrigin(connect):
        def process_redirect(self,exc):
            return exc
    if p["model"] not in MODELS or p["voice"] not in VOICES:
        raise ValueError("Unsupported configuration")
    pcm=base64.b64decode(p["audio"],validate=True)
    if not 3200<=len(pcm)<=256000 or len(pcm)%2:
        raise ValueError("Input limit")
    url="wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?"+urlencode({"key":validate_key(p["key"])})
    async with asyncio.timeout(35):
        async with FixedOrigin(url,proxy=None,open_timeout=10,close_timeout=3,max_size=262144) as ws:
            instructions="Administrator fictional voice preview. No tools or customer data. Answer briefly in "+p["language"]+". Agent greeting: "+p["greeting"]+"\nAgent instructions: "+p["instructions"]
            await ws.send(json.dumps({"setup":{"model":"models/"+p["model"],"generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":p["voice"]}}}},"systemInstruction":{"parts":[{"text":instructions}]},"inputAudioTranscription":{},"outputAudioTranscription":{},"realtimeInputConfig":{"automaticActivityDetection":{"disabled":True}}}}))
            for _ in range(32):
                event=await receive(ws,"setup_timeout",8)
                if "setupComplete" in event:break
                if "error" in event:raise ValueError("Setup failed")
            else:raise ValueError("Setup missing")
            for message in audio_events(pcm):
                await ws.send(json.dumps(message))
            output=bytearray()
            inp,out=[],[]
            for _ in range(2048):
                event=await receive(ws,"audio_response_timeout" if not output else "completion_timeout",18)
                if "error" in event or "goAway" in event:raise ValueError("Session failed")
                c=event.get("serverContent",{})
                if c.get("interrupted"):raise ValueError("Interrupted")
                inp.append(c.get("inputTranscription",{}).get("text",""))
                out.append(c.get("outputTranscription",{}).get("text",""))
                for part in c.get("modelTurn",{}).get("parts",[]):
                    blob=part.get("inlineData")
                    if blob:
                        if blob.get("mimeType")!="audio/pcm;rate=24000":raise ValueError("Audio format")
                        output.extend(base64.b64decode(blob["data"],validate=True))
                        if len(output)>MAX_PCM:raise ValueError("Output limit")
                if c.get("turnComplete"):
                    from abenext_engage.usage_policy import gemini_token_pair
                    return {"verified":True,"usage":gemini_token_pair(event.get("usageMetadata")),"audio":wav_base64(bytes(output)),"input_text":"".join(inp)[:4000],"output_text":"".join(out)[:4000]}
            raise ValueError("Incomplete response")

if __name__=="__main__":
    try:
        raw=sys.stdin.buffer.read(400001)
        if len(raw)>400000:raise ValueError("Payload limit")
        result=asyncio.run(run(json.loads(raw)))
    except Exception as exc:
        # Never expose exception text, provider URLs, keys or audio.
        from websockets.exceptions import InvalidStatus, ConnectionClosed
        code="provider_response"
        if isinstance(exc, StageTimeout):
            code=exc.stage
        elif isinstance(exc, TimeoutError):
            code="timeout"
        elif isinstance(exc, InvalidStatus):
            code={401:"authentication",403:"access",404:"model",429:"quota"}.get(exc.response.status_code,"handshake")
        elif isinstance(exc, ConnectionClosed):
            code={1008:"policy",1011:"provider_internal"}.get(exc.code,"connection_closed")
        elif isinstance(exc, OSError):
            code="network"
        elif isinstance(exc, ValueError):
            code={"Unsupported configuration":"configuration","Input limit":"audio_input","Setup failed":"setup","Setup missing":"setup","Session failed":"provider_response","Interrupted":"interrupted","Audio format":"audio_format","Output limit":"output_limit","Incomplete response":"incomplete"}.get(str(exc),"provider_response")
        result={"verified":False,"error_code":code}
    print(json.dumps(result))
