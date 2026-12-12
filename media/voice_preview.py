"""One bounded two-turn synthetic audio session, never receives microphone audio."""
import asyncio
import base64
import json
import sys
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.ai_policy import validate_key, validate_settings
from abenext_engage.voice_preview_policy import PROMPTS, MAX_PCM, validate_language, session_event, confirmed, wav_base64


async def receive(ws):
    event=json.loads(await ws.recv())
    if not isinstance(event,dict) or event.get("type")=="error":
        raise RuntimeError("Realtime event rejected")
    return event


async def dialogue(ws,settings,language,usage=None):
    await ws.send(json.dumps(session_event(settings)))
    for _ in range(32):
        event=await receive(ws)
        if event.get("type")=="session.updated":
            if not confirmed(event,settings):
                raise RuntimeError("Session settings not confirmed")
            break
    else:
        raise RuntimeError("Session acknowledgment missing")
    turns=[]
    for prompt in PROMPTS[validate_language(language)]:
        await ws.send(json.dumps({"type":"conversation.item.create","item":{"type":"message","role":"user",
                     "content":[{"type":"input_text","text":prompt}]}}))
        await ws.send(json.dumps({"type":"response.create"}))
        pcm=bytearray()
        response_id=None
        for _ in range(2048):
            event=await receive(ws)
            kind=event.get("type")
            if kind=="response.created":
                if response_id is not None:
                    raise RuntimeError("Unexpected response")
                response_id=event["response"]["id"]
            elif kind=="response.output_audio.delta":
                if not response_id or event.get("response_id")!=response_id:
                    raise RuntimeError("Unexpected audio response")
                chunk=base64.b64decode(event["delta"],validate=True)
                if len(pcm)+len(chunk)>MAX_PCM:
                    raise RuntimeError("Output limit exceeded")
                pcm.extend(chunk)
            elif kind=="response.done":
                response=event["response"]
                if not response_id or response.get("id")!=response_id or response.get("status")!="completed":
                    raise RuntimeError("Incomplete response")
                if usage is not None:
                    from abenext_engage.usage_policy import token_pair
                    usage.append(token_pair(response.get("usage")))
                turns.append(wav_base64(bytes(pcm)))
                break
        else:
            raise RuntimeError("Response event limit exceeded")
    return turns


async def check(key,settings,language,usage=None):
    from websockets.asyncio.client import connect

    class FixedOriginConnect(connect):
        def process_redirect(self,exc):
            return exc

    async with asyncio.timeout(35):
        async with FixedOriginConnect("wss://api.openai.com/v1/realtime?"+urlencode({"model":settings["realtime_model"]}),
                additional_headers={"Authorization":"Bearer "+key},proxy=None,
                open_timeout=10,close_timeout=3,max_size=262144) as ws:
            return await dialogue(ws,settings,language,usage)


def main():
    try:
        raw=sys.stdin.buffer.read(4097)
        if len(raw)>4096:
            raise ValueError("Input too large")
        payload=json.loads(raw)
        usage=[]
        turns=asyncio.run(check(validate_key(payload["key"]),validate_settings(payload["settings"]),validate_language(payload["language"]),usage))
        result={"verified":True,"turns":turns,"usage_responses":usage}
    except Exception:
        result={"verified":False}
    print(json.dumps(result))


if __name__=="__main__":
    main()
