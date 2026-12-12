"""Fixed-origin bounded synthetic Gemini Live playback."""
import asyncio
import base64
import json
import sys
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.gemini_policy import validate_key, MODELS, VOICES
from abenext_engage.voice_preview_policy import MAX_PCM, PROMPTS, validate_language, wav_base64

async def dialogue(ws, model, voice, language, usage=None):
    await ws.send(json.dumps({"setup":{"model":"models/"+model,"generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":voice}}}},"systemInstruction":{"parts":[{"text":"Fictional internal test only. Answer briefly in "+language+". No personal data."}]}}}))
    for _ in range(32):
        event=json.loads(await ws.recv())
        if "setupComplete" in event:
            break
        if "error" in event:
            raise ValueError("Setup rejected")
    else:
        raise ValueError("Setup not confirmed")
    turns=[]
    for prompt in PROMPTS[language]:
        await ws.send(json.dumps({"realtimeInput":{"text":prompt}}))
        pcm=bytearray()
        for _ in range(2048):
            event=json.loads(await ws.recv())
            if "error" in event or "goAway" in event:
                raise ValueError("Session unavailable")
            content=event.get("serverContent",{})
            if content.get("interrupted"):
                raise ValueError("Interrupted")
            for part in content.get("modelTurn",{}).get("parts",[]):
                blob=part.get("inlineData")
                if blob:
                    if blob.get("mimeType")!="audio/pcm;rate=24000":
                        raise ValueError("Unexpected audio format")
                    data=base64.b64decode(blob["data"],validate=True)
                    if len(pcm)+len(data)>MAX_PCM:
                        raise ValueError("Audio limit")
                    pcm.extend(data)
            if content.get("turnComplete"):
                if usage is not None:
                    from abenext_engage.usage_policy import gemini_token_pair
                    usage.append(gemini_token_pair(event.get("usageMetadata")))
                turns.append(wav_base64(bytes(pcm)))
                break
        else:
            raise ValueError("Incomplete response")
    return turns

async def run(payload,usage=None):
    from websockets.asyncio.client import connect
    class FixedOrigin(connect):
        def process_redirect(self,exc):
            return exc
    key=validate_key(payload["key"])
    model,voice=payload["model"],payload["voice"]
    language=validate_language(payload["language"])
    if model not in MODELS or voice not in VOICES:
        raise ValueError("Unsupported configuration")
    url="wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?"+urlencode({"key":key})
    async with asyncio.timeout(35):
        async with FixedOrigin(url,proxy=None,open_timeout=10,close_timeout=3,max_size=262144) as ws:
            return await dialogue(ws,model,voice,language,usage)

def main():
    try:
        raw=sys.stdin.buffer.read(8193)
        if len(raw)>8192:
            raise ValueError("Input limit")
        usage=[]
        result={"verified":True,"turns":asyncio.run(run(json.loads(raw),usage)),"usage_responses":usage}
    except Exception:
        result={"verified":False}
    print(json.dumps(result))
if __name__=="__main__":
    main()
