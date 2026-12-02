"""Isolated E1 media proof. One authorized call, no automatic redial."""
import argparse
import asyncio
import base64
import json
import os
import re
import statistics
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from xml.etree.ElementTree import Element, SubElement, tostring

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from abenext_engage.e1_policy import TERMINAL, load_config, validate_config
from abenext_engage.call_artifacts import Tracks, recording_policy, deadline
from abenext_engage.inbound_policy import InboundGate, decode_form

STOP = re.compile(r"\s*(stop|please stop|end call|hang up|stop the call|بس|بند کریں|کال بند کریں)[.!؟۔\s]*", re.I)


def twiml(c, nonce):
    root = Element("Response")
    recording, _ = recording_policy(c)
    disclosure = "Private test audio tracks may be retained." if recording else "No audio recording."
    transcript = "A private test transcript is retained." if c.get("ai_provider")!="Google Gemini" or c.get("transcript_enabled") else "No transcript is stored by this app."
    SubElement(root, "Say").text = ("This is an authorized Abenext AI voice test. AI processes audio. " + transcript + " " + disclosure + " Press zero or hang up to stop.")
    stream = SubElement(SubElement(root, "Connect"), "Stream", url="wss://" + urlsplit(c["public_base"]).netloc + "/engage-e1/media")
    SubElement(stream, "Parameter", name="proof", value=nonce)
    SubElement(root, "Hangup")
    return tostring(root, encoding="unicode")


def session(c):
    return {"type": "session.update", "session": {
        "type": "realtime",
        "instructions": ("You are Abenext Engage, an AI test agent. Use natural Urdu and English, including code switching. Use fictional data only. Ask for a fictional document commitment. Repeat exact date, time and Asia/Karachi timezone and ask for confirmation. A promise is not proof of receipt. Never request real personal or financial information. Stop immediately when asked. Keep replies short. No tools."),
        "output_modalities": ["audio"], "max_output_tokens": 256,
        "audio": {"input": {"format": {"type": "audio/pcmu"},
                            "turn_detection": {"type": "server_vad", "create_response": True, "interrupt_response": True},
                            "transcription": {"model": "gpt-4o-mini-transcribe"}},
                  "output": {"format": {"type": "audio/pcmu"}, "voice": c["voice"]}}
    }}


def authorized_start(start, c, sid, nonce):
    if not isinstance(start, dict):
        return False
    params = start.get("customParameters")
    fmt = start.get("mediaFormat")
    return bool(sid and nonce and isinstance(params, dict) and isinstance(fmt, dict)
                and start.get("callSid") == sid
                and start.get("accountSid") == c["account_sid"]
                and params.get("proof") == nonce
                and fmt.get("encoding") == "audio/x-mulaw"
                and fmt.get("sampleRate") == 8000
                and fmt.get("channels") == 1
                and isinstance(start.get("streamSid"), str) and start["streamSid"])


class StreamGate:
    """Single-use stream claim. All calls occur on the same event loop."""
    def __init__(self, c, nonce, validator):
        self.config = c
        self.nonce = nonce
        self.validator = validator
        self.claimed = False

    def handshake(self, signature):
        if self.claimed or not signature:
            return False
        external = self.config["public_base"] + "/engage-e1/media"
        try:
            return any(self.validator.validate(url, {}, signature)
                       for url in (external, external.replace("https://", "wss://", 1)))
        except Exception:
            return False

    def claim(self, start, sid):
        if self.claimed or not authorized_start(start, self.config, sid, self.nonce):
            return False
        self.claimed = True
        return True


def write_evidence(path, data):
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def ai_connection(c):
    if c.get("ai_provider")=="Google Gemini":
        from abenext_engage.gemini_telephone_session import connection
        return connection(c["gemini_api_key"])
    from websockets.asyncio.client import connect

    class FixedOriginConnect(connect):
        def process_redirect(self, exc):
            return exc

    return FixedOriginConnect("wss://api.openai.com/v1/realtime?" + urlencode({"model": c["model"]}),
                   additional_headers={"Authorization": "Bearer " + c["openai_api_key"]},
                   open_timeout=10, close_timeout=5, max_size=2**20, proxy=None)


async def configure(ai, c):
    if c.get("ai_provider")=="Google Gemini":
        from abenext_engage.gemini_telephone_session import configure as gemini_configure, setup
        return await gemini_configure(ai,setup(c["model"],c["voice"],c.get("language","English + Urdu"),c.get("greeting",""),c.get("instructions","")))
    await ai.send(json.dumps(session(c)))
    async with asyncio.timeout(15):
        while True:
            event = json.loads(await ai.recv())
            if event["type"] == "session.updated":
                return
            if event["type"] == "error":
                raise RuntimeError("AI session rejected")


async def check_providers(c, client, connect_ai=ai_connection):
    # Read-only carrier request and AI session negotiation. Never create a call,
    # submit audio, or request a model response here.
    account = await asyncio.to_thread(client.api.accounts(c["account_sid"]).fetch)
    if account.status != "active":
        raise RuntimeError("Carrier account inactive")
    async with connect_ai(c) as ai:
        await configure(ai, c)
    return {"carrier_account": "active", "ai_session": "configured",
            "call_placed": False, "audio_sent": False,
            "number_authorization_verified": False, "cost_verified": False}


async def preflight(c):
    from twilio.http.http_client import TwilioHttpClient
    from twilio.rest import Client

    client = Client(c["account_sid"], c["auth_token"], http_client=TwilioHttpClient(timeout=10))
    async with asyncio.timeout(45):
        return await check_providers(c, client)


async def run(c, result, inbound=False):
    import uvicorn
    from starlette.applications import Starlette
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route, WebSocketRoute
    from starlette.websockets import WebSocketDisconnect
    from twilio.http.http_client import TwilioHttpClient
    from twilio.request_validator import RequestValidator
    from twilio.rest import Client
    import urllib.request

    client = Client(c["account_sid"], c["auth_token"], http_client=TwilioHttpClient(timeout=10))
    validator = RequestValidator(c["auth_token"])
    nonce = uuid.uuid4().hex
    record_enabled, retention_days = recording_policy(c)
    tracks = Tracks(record_enabled)
    data = {"recording_requested":record_enabled,"recording_tracks":[],"recording_truncated":False,
            "artifact_delete_by_utc":deadline(retention_days), "carrier_status": "unknown", "audio_frames": 0, "latency_ms": [],
            "interruptions": 0, "usage": [], "transcript": [], "recording": False,
            "model": c["model"], "cost_reconciled": False}
    sid_ready, finished = asyncio.Event(), asyncio.Event()
    gate = StreamGate(c, nonce, validator)
    incoming_gate = InboundGate(c, validator) if inbound else None
    incoming_ready = False
    data["direction"] = "inbound" if inbound else "outbound"
    data["ai_provider"] = c.get("ai_provider","OpenAI")

    def save():
        write_evidence(result, data)

    async def health(request):
        return PlainTextResponse("engage-e1-ready")

    async def incoming(request):
        if not incoming_ready or not incoming_gate or request.url.query or request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/x-www-form-urlencoded":
            return PlainTextResponse("Unavailable", status_code=403)
        try:
            body = bytearray()
            async with asyncio.timeout(5):
                async for chunk in request.stream():
                    body.extend(chunk)
                    if len(body) > 16384:
                        raise ValueError("Body limit")
            form = decode_form(bytes(body))
            validate_config(c)
            sid = incoming_gate.claim(form, request.headers.get("x-twilio-signature", ""))
            if not sid:
                return PlainTextResponse("Unavailable", status_code=403)
            data["call_sid"] = sid
            save()  # Durable identity before granting media access.
            sid_ready.set()
            return PlainTextResponse(twiml(c, nonce), media_type="application/xml")
        except Exception:
            return PlainTextResponse("Unavailable", status_code=403)

    async def handler(ws):
        if not gate.handshake(ws.headers.get("x-twilio-signature", "")):
            await ws.close(code=1008)
            return
        await ws.accept()
        claimed = False
        try:
            start = None
            for _ in range(3):
                msg = await asyncio.wait_for(ws.receive_json(), 8)
                if msg.get("event") == "start":
                    start = msg["start"]
                    break
            await asyncio.wait_for(sid_ready.wait(), 15)
            if not gate.claim(start, data.get("call_sid")):
                await ws.close(code=1008)
                return
            claimed = True
            stream = start["streamSid"]
            if c.get("ai_provider")=="Google Gemini":
                from abenext_engage.gemini_telephone_session import Bridge, relay, setup
                bridge=Bridge(stream,tracks=tracks,retain_transcript=c.get("transcript_enabled") is True)
                try:
                    async with ai_connection(c) as ai:
                        await relay(ws,ai,bridge,setup(c["model"],c["voice"],c.get("language","English + Urdu"),c.get("greeting",""),c.get("instructions","")),seconds=c["max_seconds"],greet=c.get("automatic_greeting") is True)
                    data["relay_completed"]=True
                finally:
                    bridge.flush_transcript()
                    data["transcript"]=bridge.transcript
                    data.update(input_frames=bridge.received,audio_frames=bridge.sent,
                                completed_turns=bridge.turns,acknowledged_frames=bridge.acknowledged,
                                interruptions=bridge.interruptions,stop_requested=bridge.stop_requested)
                return
            speech_end = None
            playing = None
            marks = {}
            played = generated = index = 0
            blocked = set()
            reported_responses = set()
            async with ai_connection(c) as ai:
                await configure(ai, c)

                async def send(obj):
                    await ai.send(json.dumps(obj))

                await send({"type": "response.create", "response": {"instructions": "Greet the authorized tester briefly in Urdu and English and ask which language to use."}})

                async def inbound():
                    nonlocal played
                    while True:
                        m = await ws.receive_json()
                        kind = m.get("event")
                        if m.get("streamSid") != stream:
                            raise ValueError("Stream mismatch")
                        if kind == "media":
                            payload = m["media"]["payload"]
                            if len(payload) > 16384:
                                raise ValueError("Oversize media")
                            tracks.append("tester", payload)
                            await send({"type": "input_audio_buffer.append", "audio": payload})
                        elif kind == "mark":
                            value = marks.pop(m["mark"]["name"], None)
                            if value and playing == value[0]:
                                played = max(played, value[1])
                        elif kind == "dtmf" and m["dtmf"]["digit"] == "0":
                            data["stop_requested"] = True
                            return
                        elif kind == "stop":
                            return

                async def outbound():
                    nonlocal speech_end, playing, played, generated, index
                    async for raw in ai:
                        e = json.loads(raw)
                        k = e["type"]
                        if k == "input_audio_buffer.speech_stopped":
                            speech_end = time.monotonic()
                        elif k == "input_audio_buffer.speech_started" and playing and generated > played:
                            data["interruptions"] += 1
                            blocked.add(playing)
                            await ws.send_json({"event": "clear", "streamSid": stream})
                            marks.clear()
                            await send({"type": "conversation.item.truncate", "item_id": playing, "content_index": 0, "audio_end_ms": played})
                            playing = None
                        elif k == "response.output_audio.delta":
                            item = e["item_id"]
                            if item in blocked:
                                continue
                            if item != playing:
                                playing = item
                                played = generated = 0
                            if speech_end is not None:
                                data["latency_ms"].append(round((time.monotonic() - speech_end) * 1000))
                                speech_end = None
                            payload = e["delta"]
                            generated += len(base64.b64decode(payload, validate=True)) // 8
                            if generated - played > 12000:
                                raise RuntimeError("Audio queue limit")
                            index += 1
                            data["audio_frames"] += 1
                            mark = str(index)
                            marks[mark] = (item, generated)
                            await ws.send_json({"event": "media", "streamSid": stream, "media": {"payload": payload}})
                            tracks.append("agent_sent", payload)
                            await ws.send_json({"event": "mark", "streamSid": stream, "mark": {"name": mark}})
                        elif k in {"response.output_audio_transcript.done", "conversation.item.input_audio_transcription.completed"}:
                            transcript = str(e.get("transcript", ""))[:2000]
                            if len(data["transcript"]) < 100:
                                data["transcript"].append({"role": "agent" if k.startswith("response") else "tester", "text": transcript})
                            if k.startswith("conversation") and STOP.fullmatch(transcript):
                                data["stop_requested"] = True
                                return
                        elif k == "response.done":
                            response = e.get("response", {})
                            response_id = response.get("id")
                            if not isinstance(response_id, str) or not response_id:
                                raise RuntimeError("Missing response identity")
                            if response_id not in reported_responses:
                                if len(reported_responses) >= 1000:
                                    raise RuntimeError("Response evidence bound exceeded")
                                reported_responses.add(response_id)
                                data["usage"].append(response.get("usage"))
                                save()
                        elif k == "error":
                            raise RuntimeError("AI stream error")
                tasks = [asyncio.create_task(inbound()), asyncio.create_task(outbound())]
                try:
                    done, _ = await asyncio.wait(tasks, timeout=c["max_seconds"], return_when=asyncio.FIRST_COMPLETED)
                    if not done:
                        data["error"] = "Media timeout"
                    for task in done:
                        task.result()
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
        except WebSocketDisconnect:
            if claimed and c.get("ai_provider")=="Google Gemini":
                data["error"]="Carrier disconnected without confirmed stop"
        except Exception as exc:
            if claimed:
                data["error"] = type(exc).__name__
        finally:
            if claimed:
                finished.set()
                save()
            try:
                await ws.close()
            except Exception:
                pass

    server = uvicorn.Server(uvicorn.Config(
        Starlette(routes=[Route("/engage-e1/health", health), WebSocketRoute("/engage-e1/media", handler)] + ([Route("/engage-e1/incoming", incoming, methods=["POST"])] if inbound else [])),
        host="127.0.0.1", port=c["port"], log_level="critical", access_log=False, ws_max_size=65536))
    task = asyncio.create_task(server.serve())
    call = None
    try:
        for _ in range(100):
            if server.started:
                break
            if task.done():
                raise RuntimeError("Media server failed")
            await asyncio.sleep(0.1)
        if not server.started:
            raise RuntimeError("Media startup timed out")

        def check_proxy():
            with urllib.request.urlopen(c["public_base"] + "/engage-e1/health", timeout=10) as response:
                if response.read(100) != b"engage-e1-ready":
                    raise RuntimeError("Proxy health mismatch")

        await asyncio.to_thread(check_proxy)
        account = await asyncio.to_thread(client.api.accounts(c["account_sid"]).fetch)
        if account.status != "active":
            raise RuntimeError("Carrier account inactive")
        async with ai_connection(c) as ai:
            await configure(ai, c)
        validate_config(c)  # Authorization may have expired during provider preflight.
        if inbound:
            if c.get("inbound_authorized") is not True:
                raise ValueError("Separate inbound authorization required")
            data["waiting_for_inbound"] = True
            save()
            incoming_ready = True
            try:
                await asyncio.wait_for(sid_ready.wait(), 60)
            finally:
                incoming_ready = False
            call = await asyncio.to_thread(client.calls(data["call_sid"]).fetch)
        else:
            data["dial_requested"] = True
            save()
            call = await asyncio.to_thread(client.calls.create, to=c["to_number"], from_=c["from_number"],
                                           twiml=twiml(c, nonce), time_limit=c["max_seconds"], timeout=20, record=False)
            data["call_sid"] = call.sid
            save()
            sid_ready.set()
        deadline = time.monotonic() + c["max_seconds"] + 40
        while time.monotonic() < deadline:
            call = await asyncio.to_thread(client.calls(call.sid).fetch)
            data["carrier_status"] = call.status
            if call.status in TERMINAL or finished.is_set():
                break
            await asyncio.sleep(2)
    except Exception as exc:
        data["error"] = type(exc).__name__
    finally:
        incoming_ready = False
        if inbound and call is None and data.get("call_sid"):
            try:
                call = await asyncio.to_thread(client.calls(data["call_sid"]).fetch)
            except Exception:
                data["error"] = "Carrier reconciliation required"
        if call:
            try:
                if call.status not in TERMINAL:
                    await asyncio.to_thread(client.calls(call.sid).update, status="completed" if call.status == "in-progress" else "canceled")
                call = await asyncio.to_thread(client.calls(call.sid).fetch)
                data.update(carrier_status=call.status, duration_seconds=call.duration,
                            carrier_price=call.price, carrier_currency=call.price_unit)
            except Exception:
                data["carrier_status"] = "unknown"
                data["error"] = "Carrier reconciliation required"
        if data["latency_ms"]:
            data["median_server_turn_ms"] = statistics.median(data["latency_ms"])
        server.should_exit = True
        try:
            await asyncio.wait_for(task, 15)
        finally:
            try:
                data["recording_tracks"] = tracks.write(result)
                data["recording_truncated"] = tracks.truncated
                data["recording"] = bool(data["recording_tracks"])
            except Exception:
                data["error"] = "Private artifact write requires review"
            save()


def main():
    p = argparse.ArgumentParser()
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--run", action="store_true")
    action.add_argument("--incoming", action="store_true")
    action.add_argument("--preflight", action="store_true")
    p.add_argument("config")
    p.add_argument("result", nargs="?")
    a = p.parse_args()
    try:
        if a.config=="-":
            raw=sys.stdin.buffer.read(65537)
            if len(raw)>65536:
                raise ValueError("Protected input limit")
            c=validate_config(json.loads(raw))
        else:
            c=load_config(a.config)
        if a.run or a.incoming:
            if a.incoming and c.get("inbound_authorized") is not True:
                raise ValueError("Separate inbound authorization required")
            if not a.result:
                raise ValueError("Result path required")
            asyncio.run(run(c, Path(a.result), inbound=a.incoming))
        elif a.preflight:
            print(json.dumps(asyncio.run(preflight(c))))
        else:
            print("Protected E1 configuration validated; live access not tested")
    except Exception as exc:
        print("E1 stopped: " + type(exc).__name__)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
