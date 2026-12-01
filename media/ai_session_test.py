"""Isolated subprocess: one Realtime configuration event, never audio or generation."""
import asyncio
import json
import sys
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.ai_policy import validate_key, validate_settings, session_update, matches_session


async def negotiate(ws,model,voice):
    await ws.send(json.dumps(session_update(voice)))
    async with asyncio.timeout(15):
        for _ in range(32):
            event=json.loads(await ws.recv())
            if not isinstance(event,dict) or event.get("type")=="error":
                return False
            if event.get("type")=="session.updated":
                return matches_session(event,model,voice)
            if str(event.get("type","")).startswith("response."):
                return False
    return False


async def check(key,settings):
    from websockets.asyncio.client import connect

    class FixedOriginConnect(connect):
        def process_redirect(self, exc):
            return exc

    model,voice=settings["realtime_model"],settings["voice"]
    async with asyncio.timeout(30):
        async with FixedOriginConnect("wss://api.openai.com/v1/realtime?"+urlencode({"model":model}),
                additional_headers={"Authorization":"Bearer "+key},proxy=None,
                open_timeout=10,close_timeout=3,max_size=262144) as ws:
            return await negotiate(ws,model,voice)


def main():
    try:
        payload=json.loads(sys.stdin.buffer.read(4097))
        key=validate_key(payload["key"])
        settings=validate_settings(payload["settings"])
        ok=asyncio.run(check(key,settings))
    except Exception:
        ok=False
    # No remote content or exception detail is printed.
    print(json.dumps({"verified":ok}))


if __name__=="__main__":
    main()
