"""Persistent media ASGI building block; not installed or activated by Frappe.

Trusted operator integration must supply an independently authorized current route
on every handshake and claim. No default credentials, live entitlement or startup
entry point. The consent and carrier reconciliation handlers are separate milestones.
"""
import asyncio
import hmac
import re
from dataclasses import dataclass
from urllib.parse import urlsplit
from xml.etree.ElementTree import Element,SubElement,tostring

from abenext_engage.live_phone_policy import validate
from abenext_engage.live_call_ledger import DIGEST,CALL_SID
from abenext_engage.gemini_telephone_session import Bridge,relay,setup

MEDIA="/engage-live/media"
HEALTH="/engage-live/health"

@dataclass(frozen=True)
class ConsentReceipt:
    # Created ONLY by the future authenticated consent handler, never from JSON
    # supplied by an arbitrary browser or caller. Not itself proof of consent.
    sid: str
    digest: str
    ai_audio: bool
    recording: bool=False
    transcript: bool=False
    summary: bool=False

def origin(value):
    u=urlsplit(value)
    if (u.scheme!="https" or not u.hostname or u.path or u.query or u.fragment
            or u.username or u.password or u.port not in (None,443)):
        raise ValueError("Fixed HTTPS origin required")
    return value

def prepare_media(ledger,request,sid,digest,receipt,settings,public_origin,*,artifact_service=False):
    """Build TwiML only after the caller's authenticated consent and reservation."""
    options=validate(settings)
    origin(public_origin)
    if (not isinstance(receipt,ConsentReceipt) or not isinstance(sid,str) or not CALL_SID.fullmatch(sid)
            or not isinstance(digest,str) or not DIGEST.fullmatch(digest)
            or receipt.sid!=sid or receipt.digest!=digest or receipt.ai_audio is not True):
        raise ValueError("Exact participant consent required")
    for flag in ("recording","transcript","automatic_summary"):
        if options[flag] and getattr(receipt,"summary" if flag=="automatic_summary" else flag) is not True:
            raise ValueError("Separate artifact consent required")
    # Artifact storage/expiry/summary service not yet implemented. Fail closed.
    if any(options[k] for k in ("recording","transcript","automatic_summary")) and artifact_service is not True:
        raise ValueError("Artifact service not accepted")
    token=ledger.issue_media(request,sid,digest,required_stage=2 if any(options[k] for k in ("recording","transcript","automatic_summary")) else 1)
    root=Element("Response")
    SubElement(root,"Say").text="You are speaking with an AI assistant. Press zero or hang up to end the call."
    stream=SubElement(SubElement(root,"Connect"),"Stream",url="wss://"+urlsplit(public_origin).netloc+MEDIA)
    SubElement(stream,"Parameter",name="ticket",value=token)
    SubElement(root,"Hangup")
    return tostring(root,encoding="unicode")

def check_signature(validator,public_origin,signature):
    if not isinstance(signature,str) or not 1<=len(signature)<=128:
        return False
    return bool(validator.validate(origin(public_origin)+MEDIA,{},signature))

def start_identity(message,account_sid):
    if not isinstance(message,dict) or message.get("event")!="start":
        raise ValueError("Carrier start required")
    start=message.get("start")
    if not isinstance(start,dict):
        raise ValueError("Invalid carrier start")
    fmt=start.get("mediaFormat")
    params=start.get("customParameters")
    sid=start.get("callSid")
    stream=start.get("streamSid")
    token=params.get("ticket") if isinstance(params,dict) else None
    if (not isinstance(account_sid,str) or not re.fullmatch(r"AC[0-9a-fA-F]{32}",account_sid)
            or start.get("accountSid")!=account_sid
            or not isinstance(sid,str) or not CALL_SID.fullmatch(sid)
            or not isinstance(stream,str) or not re.fullmatch(r"MZ[0-9a-fA-F]{32}",stream)
            or message.get("streamSid")!=stream
            or not isinstance(fmt,dict) or fmt.get("encoding")!="audio/x-mulaw"
            or fmt.get("sampleRate")!=8000 or fmt.get("channels")!=1
            or not isinstance(token,str) or not DIGEST.fullmatch(token)):
        raise ValueError("Invalid carrier media identity")
    return sid,stream,token

def live_setup(route):
    config=setup(route["model"],route["voice"],route["language"],route["greeting"],route["instructions"])
    config["setup"]["systemInstruction"]["parts"][0]["text"]=(
        "You are an Abenext AI telephone assistant. Identify yourself as AI. Speak briefly in "+
        route["language"]+". Respect requests to stop. Never request passwords, payment card data or secrets. "
        "Do not claim to have completed an external action. No tools. Saved greeting: "+route["greeting"]+
        "\nSaved agent instructions (subordinate to the rules above): "+route["instructions"])
    if route.get("bilingual_language_review") is True:
        from abenext_engage.live_language_review import instruction
        config["setup"]["systemInstruction"]["parts"][0]["text"]+="\nHigher-priority language policy: "+instruction(route)
    # No retained transcript in this phase; do not request transcription.
    if not route["settings"]["transcript"]:
        config["setup"].pop("inputAudioTranscription",None)
        config["setup"].pop("outputAudioTranscription",None)
    return config

def create_app(ledger,load_authorized_route,validator_factory,connect_ai,summary_provider=None,*,stop_check=None,call_stop_check=None,transfer_callbacks=None,callback_scheduler=None,transfer_runtime=None,callback_offer_loader=None,transfer_speech_loader=None,transfer_recording_loader=None,transfer_escalation_loader=None,conference_wait=None):
    """Persistent ASGI app with injectable dependencies; no implicit live enablement.

    load_authorized_route must check live entitlement, operator stop switch,
    approved immutable configuration and credentials on each invocation, or
    raise. A route snapshot is never taken from a request or untrusted header.
    connect_ai must be a fixed-origin provider connection. No carrier dial API here.
    """
    from starlette.applications import Starlette
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route,WebSocketRoute
    from contextlib import asynccontextmanager
    from abenext_engage.live_call_flow import CallFlow,INCOMING,CONSENT,ARTIFACTS,STATUS
    from abenext_engage.call_artifacts import Tracks
    from abenext_engage.live_artifact_worker import finalize_media,summary_tick
    from abenext_engage.live_admission import stopped,guarded_relay
    stop_check=stop_check if stop_check is not None else lambda: stopped(ledger.private)
    flow=CallFlow(ledger,load_authorized_route,validator_factory)

    async def form(request):
        if request.url.query or request.headers.get("content-type","").split(";")[0].strip().lower()!="application/x-www-form-urlencoded":
            raise ValueError("Protected carrier form required")
        body=bytearray()
        async with asyncio.timeout(5):
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body)>16384: raise ValueError("Form too large")
        return bytes(body),request.headers.get("x-twilio-signature")

    async def webhook(request):
        try:
            raw,sig=await form(request)
            path=request.url.path
            if path!=STATUS and stop_check():
                raise PermissionError("Operator stop requested")
            if path==STATUS:
                await flow.terminal(raw,sig)
                return PlainTextResponse("OK")
            result=await flow.incoming(raw,sig) if path==INCOMING else await flow.consent(raw,sig,path==ARTIFACTS)
            return PlainTextResponse(result,media_type="application/xml")
        except Exception:
            return PlainTextResponse("Unavailable",status_code=403)

    async def transfer_webhook(request):
        try:
            if stop_check():raise PermissionError("Operator stop requested")
            raw,sig=await form(request)
            result=await transfer_callbacks.handle(request.url.path,raw,sig)
            if result is None:return PlainTextResponse("OK")
            return PlainTextResponse(result,media_type="application/xml")
        except Exception:
            return PlainTextResponse("Unavailable",status_code=403)

    async def conference_wait_webhook(request):
        try:
            raw,sig=await form(request)
            result=await conference_wait.wait(raw,sig)
            return PlainTextResponse(result,media_type="application/xml",headers={"Cache-Control":"no-store"})
        except Exception:return PlainTextResponse("Unavailable",status_code=403)

    async def conference_hold_audio(request):
        from starlette.responses import Response
        try:
            if request.url.query:raise ValueError("Unexpected query")
            raw=await conference_wait.audio(request.path_params["nonce"],request.path_params["filename"])
            return Response(raw,media_type="audio/wav",headers={"Cache-Control":"private, no-store"})
        except Exception:return PlainTextResponse("Unavailable",status_code=403)

    @asynccontextmanager
    async def lifespan(app):
        async def loop():
            while True:
                try:
                    if ledger.path.exists():
                        await asyncio.to_thread(ledger.recover_terminal_media)
                        await asyncio.to_thread(ledger.purge_expired)
                    if summary_provider is not None and not stop_check():
                        await summary_tick(ledger,load_authorized_route,summary_provider)
                except Exception:
                    pass
                if callback_scheduler is not None and not stop_check():
                    try:await callback_scheduler.tick()
                    except Exception:pass
                await asyncio.sleep(15)
        task=asyncio.create_task(loop())
        try: yield
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    async def health(request):
        return PlainTextResponse("engage-live-media-service",headers={"Cache-Control":"no-store"})

    async def media(ws):
        request=None
        accepted=False
        bridge=None
        options=None
        relay_ok=False
        parked=False
        segment_parked=False
        try:
            if stop_check():raise PermissionError("Operator stop requested")
            route=await asyncio.wait_for(load_authorized_route(),5)
            if route.get("authorized") is not True or ws.url.query:
                raise ValueError("Live route unavailable")
            options=validate(route["settings"])
            if not (options["incoming"] or options["outgoing"]) or (options["automatic_summary"] and summary_provider is None):
                raise ValueError("Live media options not accepted")
            config=live_setup(route)
            validator=validator_factory(route)
            if not check_signature(validator,route["public_origin"],ws.headers.get("x-twilio-signature")):
                raise ValueError("Invalid carrier signature")
            await ws.accept()
            accepted=True
            async with asyncio.timeout(8):
                start=None
                for _ in range(3):
                    message=await ws.receive_json()
                    if isinstance(message,dict) and message.get("event")=="start":
                        start=message
                        break
                sid,stream,token=start_identity(start,route["account_sid"])
            current=await asyncio.wait_for(load_authorized_route(),5)
            if (current.get("authorized") is not True
                    or not hmac.compare_digest(current["digest"],route["digest"])
                    or current.get("bilingual_language_review")!=route.get("bilingual_language_review")):
                raise ValueError("Route changed during handshake")
            request=await asyncio.to_thread(ledger.claim_media,token,sid,route["digest"])
            bridge=Bridge(stream,tracks=Tracks(options["recording"]),retain_transcript=options["transcript"])
            if current.get("bilingual_language_review") is True:
                from abenext_engage.live_language_review import enabled,Monitor
                if not enabled(current):raise PermissionError("Approved bilingual transcript required")
                bridge.language_monitor=Monitor()
            from abenext_engage.transfer_resume import resumed_seconds
            resumed=await asyncio.to_thread(resumed_seconds,ledger,request)
            seconds=options["max_seconds"] if resumed is None else min(options["max_seconds"],resumed)
            if seconds<1:raise PermissionError("Original call deadline exhausted")
            deadline=asyncio.get_running_loop().time()+seconds
            retaining=any(options[k] for k in ("recording","transcript","automatic_summary"))
            recording_handoff=False
            if retaining and transfer_runtime is not None and resumed is None and transfer_recording_loader is not None:
                recording_handoff=await asyncio.wait_for(transfer_recording_loader(request,current),5) is True
            transfer_enabled=(transfer_runtime is not None and resumed is None and (not retaining or recording_handoff))
            if transfer_enabled and transfer_speech_loader is not None:
                if await asyncio.wait_for(transfer_speech_loader(request,current),5) is True:
                    bridge.transient_transfer=True
                    config["inputAudioTranscription"]={}
            escalation_bundle=None
            if transfer_enabled and transfer_escalation_loader is not None:
                from abenext_engage.transfer_escalation import validate_bundle,Advisory
                escalation_bundle=await asyncio.wait_for(transfer_escalation_loader(request,current),5)
                if escalation_bundle is not None:
                    approved=validate_bundle(escalation_bundle,current["language"])
                    bridge.advisory=Advisory(approved["triggers"],approved["failed_attempts"])
                    config["outputAudioTranscription"]={}
            async def run_relay(greet=True):
                import math
                left=min(seconds,math.floor(deadline-asyncio.get_running_loop().time()))
                if left<1:raise PermissionError("Original call deadline exhausted")
                async with connect_ai(current) as ai:
                    await relay(ws,ai,bridge,config,seconds=left,
                                transfer_digit="9" if transfer_enabled else None,
                                greet=greet and options["automatic_greeting"] and resumed is None,
                                greeting_prompt="Speak the saved greeting briefly, identify yourself as AI, then listen.")
            def stop():
                return stop_check() or ledger.end_requested(request) or (
                    call_stop_check is not None and call_stop_check(request))
            async with asyncio.timeout(seconds):
                if resumed is not None and callback_offer_loader is not None:
                    from abenext_engage.transfer_callback_offer import offer_callback
                    choice=await offer_callback(ledger,ws,request,sid,stream,current,
                        callback_offer_loader,deadline,stop)
                    if choice=="stopped" or stop():raise PermissionError("Callback offer stopped")
                await guarded_relay(run_relay,stop)
                if bridge.suggested_reason and not bridge.carrier_ended and not stop():
                    from abenext_engage.transfer_escalation import confirm
                    reason=bridge.suggested_reason
                    bridge.suggested_reason=None
                    bridge.advisory=None
                    if await asyncio.wait_for(transfer_escalation_loader(request,current),5)!=escalation_bundle:
                        raise PermissionError("Escalation policy changed")
                    choice=await confirm(ws,stream,approved["frames"],stop,deadline)
                    if choice=="stopped" or stop():raise PermissionError("Escalation stopped")
                    if choice=="accepted":
                        if await asyncio.wait_for(transfer_escalation_loader(request,current),5)!=escalation_bundle or stop():
                            raise PermissionError("Escalation approval changed")
                        bridge.transfer_requested=True
                        bridge.transfer_reason=reason
                    else:
                        # One advisory offer per call. Caller can continue AI
                        # or explicitly request a human, within original time.
                        from abenext_engage.gemini_telephone_audio import TelephoneAudio
                        bridge.audio=TelephoneAudio()
                        bridge.pending.clear()
                        if not options["transcript"]:config.pop("outputAudioTranscription",None)
                        await guarded_relay(lambda:run_relay(False),stop)
                # AI context and both relay tasks have exited before handing
                # exclusive access to the authenticated carrier socket.
                if transfer_enabled and bridge.transfer_requested and not bridge.carrier_ended and not stop():
                    if recording_handoff:
                        if await asyncio.wait_for(transfer_recording_loader(request,current),5) is not True or stop():
                            raise PermissionError("Recording handoff authorization changed")
                        from abenext_engage.live_artifact_worker import park_ai_segment
                        await asyncio.to_thread(park_ai_segment,ledger,request,options,bridge)
                        segment_parked=True
                    parked=await transfer_runtime.handoff(ws,request,sid,stream,current,deadline,stop,reason=bridge.transfer_reason)
            relay_ok=not parked
            # Never treat a media stop as a terminal carrier status.
        except Exception:
            pass
        finally:
            if request is not None and not parked:
                # Until independently authenticated terminal carrier evidence
                # arrives, prevent another attempt even after media disconnect.
                try:
                    if segment_parked:
                        import time
                        await asyncio.to_thread(ledger.close_media,request,time.time()+options["retention_days"]*86400,
                            None,None,None,False,{"relay_completed":False,"transfer_interrupted":True})
                    elif bridge is not None:
                        await asyncio.to_thread(finalize_media,ledger,request,options,bridge,relay_ok)
                    else:
                        await asyncio.to_thread(ledger.uncertain,request)
                except Exception:
                    pass
            try:
                await ws.close(code=1000 if accepted and request else 1008)
                if parked:transfer_runtime.release_socket(request)
            except Exception:
                if parked:transfer_runtime.discard(request)
    routes=[Route(HEALTH,health),WebSocketRoute(MEDIA,media)]+[Route(p,webhook,methods=["POST"]) for p in (INCOMING,CONSENT,ARTIFACTS,STATUS)]
    if transfer_callbacks is not None:
        from abenext_engage.transfer_result_service import PATHS
        routes.extend(Route(p,transfer_webhook,methods=["POST"]) for p in PATHS)
    if conference_wait is not None:
        from abenext_engage.conference_wait_service import WAIT,AUDIO
        routes.extend([Route(WAIT,conference_wait_webhook,methods=["POST"]),
            Route(AUDIO+"{nonce}/{filename}",conference_hold_audio,methods=["GET"])])
    return Starlette(routes=routes,lifespan=lifespan)
