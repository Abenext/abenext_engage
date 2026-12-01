"""Loopback-only operator speech lab, one authenticated browser, one bounded session."""
import asyncio
import base64
import hmac
import json
import logging
import secrets
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.ai_policy import validate_key,validate_settings
from abenext_engage.voice_preview_policy import confirmed, validate_language
from abenext_engage.speech_test_policy import PORT,MAX_TURNS,MAX_INPUT,MIN_INPUT,MAX_OUTPUT,SESSION_SECONDS,configuration,valid_chunk

ORIGIN=f"http://127.0.0.1:{PORT}"


async def emit(ws,event,**fields):
    await ws.send(json.dumps({"type":event,**fields}))


async def relay(browser,ai,settings,language):
    """Stream PCM chunks; manual commit; terminal interrupt avoids unheard-history reuse."""
    await ai.send(json.dumps(configuration(settings,language)))
    async with asyncio.timeout(15):
        for _ in range(32):
            event=json.loads(await ai.recv())
            if event.get("type")=="error":
                raise RuntimeError("Configuration rejected")
            if event.get("type")=="session.updated":
                if not confirmed(event,settings):
                    raise RuntimeError("Session mismatch")
                break
        else:
            raise RuntimeError("No session acknowledgment")
    state="idle"
    input_bytes=output_bytes=turns=0
    response_id=None
    started=0.0
    latency=None
    await emit(browser,"ready",max_turns=MAX_TURNS)
    async def input_loop():
        nonlocal state,input_bytes,output_bytes,turns,response_id,started,latency
        async for message in browser:
            if isinstance(message,bytes):
                if state!="recording":
                    raise ValueError("Unexpected audio")
                input_bytes=valid_chunk(message,input_bytes,MAX_INPUT)
                await emit(ai,"input_audio_buffer.append",audio=base64.b64encode(message).decode("ascii"))
                continue
            event=json.loads(message)
            if not isinstance(event,dict) or set(event)!={"type"}:
                raise ValueError("Invalid control")
            kind=event["type"]
            if kind=="stop":
                if state=="responding":
                    state="stopping"
                    # If response.created has not arrived, cancellation without ID is allowed.
                    await emit(ai,"response.cancel",**({"response_id":response_id} if response_id else {}))
                    await emit(browser,"cancel_requested")
                    # No continuation; close if confirmation isn't received promptly.
                    await asyncio.sleep(3)
                return
            if kind=="start" and state=="idle" and turns<MAX_TURNS:
                state="recording"
                input_bytes=0
                continue
            if kind=="commit" and state=="recording" and MIN_INPUT<=input_bytes<=MAX_INPUT:
                turns+=1
                state="responding"
                output_bytes=0
                response_id=None
                latency=None
                started=time.monotonic()
                await emit(ai,"input_audio_buffer.commit")
                await emit(ai,"response.create")
                continue
            raise ValueError("Control not valid in current state")
    async def output_loop():
        nonlocal state,output_bytes,response_id,latency
        async for raw in ai:
            event=json.loads(raw)
            kind=event.get("type")
            if kind=="error":
                raise RuntimeError("Provider rejected event")
            if kind=="response.created":
                if state not in ("responding","stopping") or response_id is not None:
                    raise RuntimeError("Unexpected response")
                response_id=event["response"]["id"]
            elif kind=="response.output_audio.delta":
                if state=="stopping":
                    continue
                if state!="responding" or not response_id or event.get("response_id")!=response_id:
                    raise RuntimeError("Unexpected audio")
                chunk=base64.b64decode(event["delta"],validate=True)
                # Provider chunks may exceed browser input chunk size.
                if not chunk or len(chunk)%2 or output_bytes+len(chunk)>MAX_OUTPUT:
                    raise RuntimeError("Output bound exceeded")
                output_bytes+=len(chunk)
                if latency is None:
                    latency=round((time.monotonic()-started)*1000)
                    await emit(browser,"latency",milliseconds=latency)
                await browser.send(chunk)
            elif kind=="response.done":
                response=event["response"]
                if response.get("id")!=response_id or not response_id:
                    raise RuntimeError("Unexpected completion")
                if state=="stopping":
                    await emit(browser,"cancel_result",confirmed=response.get("status")=="cancelled")
                    return
                if state!="responding" or response.get("status")!="completed" or not output_bytes:
                    raise RuntimeError("Incomplete response")
                state="idle"
                await emit(browser,"turn_done",remaining=MAX_TURNS-turns)
                if turns==MAX_TURNS:
                    return
    tasks=[asyncio.create_task(input_loop()),asyncio.create_task(output_loop())]
    try:
        async with asyncio.timeout(SESSION_SECONDS):
            done,_=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)


async def serve_once(key,settings,language):
    from websockets.asyncio.client import connect
    from websockets.asyncio.server import serve
    from http import HTTPStatus
    class FixedOriginConnect(connect):
        def process_redirect(self,exc):
            return exc
    token=secrets.token_urlsafe(32)
    used=False
    finished=asyncio.Event()
    directory=Path(__file__).resolve().parent

    async def request(connection,req):
        try:
            if req.headers.get("Host")!=f"127.0.0.1:{PORT}":
                return connection.respond(HTTPStatus.FORBIDDEN,"Loopback only")
        except Exception:
            return connection.respond(HTTPStatus.FORBIDDEN,"Loopback only")
        if req.path=="/ws":
            return None
        if req.path not in ("/","/speech_lab.js"):
            return connection.respond(HTTPStatus.NOT_FOUND,"Not found")
        file="speech_lab.html" if req.path=="/" else "speech_lab.js"
        response=connection.respond(HTTPStatus.OK,(directory/file).read_text())
        response.headers["Content-Type"]="text/html; charset=utf-8" if file.endswith(".html") else "text/javascript; charset=utf-8"
        response.headers["Cache-Control"]="no-store"
        response.headers["Referrer-Policy"]="no-referrer"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Content-Security-Policy"]="default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src ws://127.0.0.1:8766; frame-ancestors 'none'; base-uri 'none'"
        return response

    async def handler(browser):
        nonlocal used
        if used:
            await browser.close(code=1008)
            return
        try:
            raw=await asyncio.wait_for(browser.recv(),5)
            auth=json.loads(raw)
            if not isinstance(auth,dict) or set(auth)!={"token","consent"} or auth["consent"] is not True or not isinstance(auth["token"],str) or not hmac.compare_digest(auth["token"],token):
                await browser.close(code=1008)
                return
        except Exception:
            await browser.close(code=1008)
            return
        # Atomic claim before first await; never reconnect or reuse this authorization.
        if used:
            await browser.close(code=1008)
            return
        used=True
        try:
            async with FixedOriginConnect("wss://api.openai.com/v1/realtime?"+urlencode({"model":settings["realtime_model"]}),
                    additional_headers={"Authorization":"Bearer "+key},proxy=None,
                    open_timeout=10,close_timeout=3,max_size=262144) as ai:
                await relay(browser,ai,settings,language)
            await emit(browser,"ended")
        except Exception:
            try:
                await emit(browser,"error",message="Session ended or unconfirmed. Reconcile charges before another test.")
            except Exception:
                pass
        finally:
            finished.set()
    async with serve(handler,"127.0.0.1",PORT,origins=[ORIGIN],process_request=request,
                     max_size=32768,max_queue=8,open_timeout=5,close_timeout=2,compression=None):
        print("Open only through your local SSH tunnel: "+ORIGIN+"/#"+token,flush=True)
        print("One browser session; never share this temporary link.",flush=True)
        try:
            await asyncio.wait_for(finished.wait(),210)
        except asyncio.TimeoutError:
            print("Authorization expired or session timed out.",flush=True)
    print("Speech lab closed; human acceptance and costs require review.",flush=True)


def main():
    logging.disable(logging.CRITICAL)
    try:
        raw=sys.stdin.buffer.read(4097)
        if len(raw)>4096:
            raise ValueError("Input too large")
        payload=json.loads(raw)
        asyncio.run(serve_once(validate_key(payload["key"]),validate_settings(payload["settings"]),validate_language(payload["language"])))
    except Exception:
        print("Speech lab could not start or complete.",flush=True)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
