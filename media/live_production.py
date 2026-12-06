"""Actual production service integration; explicit startup and signed entitlement.

Existing /engage-live ingress only. GUI calls private Unix control socket.
No public dispatch endpoint, no automatic call creation, no fallback grant.
"""
import asyncio
import contextlib
import datetime as dt
import json
import os
import stat
import socket
import time
from abenext_engage import __version__
from pathlib import Path
from abenext_engage.live_admission import stopped
from abenext_engage.live_carrier import Carrier
from abenext_engage.live_call_flow import CallFlow
from abenext_engage.live_call_ledger import Ledger,REQUEST
from abenext_engage.live_control import directory,MAX
from abenext_engage.live_media_service import create_app
from abenext_engage.gemini_telephone_session import connection
from abenext_engage.live_phone_policy import permits

class Production:
    def __init__(self,private,site,source,*,transfer_admission=None):
        self.private=Path(private)
        self.site=site
        self.source=source
        self.ledger=Ledger(private)
        self.route=None
        self.expiry=0
        self.serving=False
        self.refresh_lock=asyncio.Lock()
        self.carrier=Carrier(self.ledger,self.current,self.original)
        self.flow=CallFlow(self.ledger,self.current,self.validator)
        self.transfer_admission=transfer_admission
    def disabled(self):
        return stopped(self.private) or time.time()>=self.expiry
    async def current(self):
        if stopped(self.private):raise PermissionError("Operator stop requested")
        async with self.refresh_lock:
            try:
                response=await self.source()
                route=response["route"];expiry=response["expires"]
                if route.get("authorized") is not True or route["public_origin"]!="https://"+self.site or not time.time()<expiry<=time.time()+300 or stopped(self.private):
                    raise PermissionError("Verified exact short-lived route required")
                await asyncio.to_thread(self.ledger.archive_route,route)
                self.route=route;self.expiry=expiry
                return dict(route)
            except Exception:
                self.expiry=0
                raise
    async def original(self,digest):
        return await asyncio.to_thread(self.ledger.original_route,digest)
    def validator(self,route):
        from twilio.request_validator import RequestValidator
        return RequestValidator(route["auth_token"])
    async def summary(self,route,transcript):
        from gemini_review import run
        config={"model":route["summary_model"],"key":route["ai_key"]}
        payload={"model":route["summary_model"],"language":route["language"],"transcript":transcript}
        result=await asyncio.to_thread(run,config,payload,live=True)
        if not result.get("verified"):raise ValueError("Summary not confirmed")
        return result["answer"]
    def app(self):
        from starlette.responses import JSONResponse
        from starlette.routing import Route
        from abenext_engage.live_runtime_policy import HEALTH_PATH,production_health
        stop=lambda: not self.serving or self.disabled()
        extra={}
        # Independently approved admission implementation only. No default
        # provider access or entitlement bypass.
        if self.transfer_admission is not None:
            from abenext_engage.transfer_runtime import TransferRuntime
            from abenext_engage.transfer_result_service import TransferCallbacks
            from abenext_engage.transfer_callback_scheduler import CallbackScheduler
            a=self.transfer_admission
            async def transfer_assets(ctx):
                # Optional manifest-backed loader; approval must come from
                # the independently authorized admission implementation.
                if not callable(getattr(a,"audio_manifest",None)):
                    return await a.assets(ctx)
                from abenext_engage.transfer_audio_bundle import approved_assets
                route=await self.current()
                if stop() or route["digest"]!=ctx["digest"]:
                    raise PermissionError("Audio route changed")
                record=await a.audio_manifest(ctx,route)
                if not isinstance(record,dict) or set(record)!={"manifest","owner_digest"}:
                    raise PermissionError("Independent audio approval required")
                assets=await asyncio.to_thread(approved_assets,self.private,ctx,route["language"],
                    record["manifest"],record["owner_digest"])
                if stop() or await self.current()!=route:
                    raise PermissionError("Audio route changed")
                return assets
            runtime=TransferRuntime(self.ledger,self.carrier,a.context,transfer_assets,a.resume_evidence)
            def transfer_validator(ctx):
                r=self.route
                if stop() or not r or any(r[k]!=ctx[k] for k in ("digest","account_sid","public_origin")):
                    raise PermissionError("Exact current transfer route required")
                return self.validator(r)
            callbacks=TransferCallbacks(self.ledger,runtime.current_context,
                transfer_validator,self.carrier.read_transfer_child,resume=runtime.resume)
            async def resolve(request):
                route,peer=await self.carrier.read_callback_peer(request)
                if await a.callback_allowed(request,route,peer) is not True or stop():
                    raise PermissionError("Current callback permission denied")
                return {"authorized":True,"route":route,"peer":peer}
            scheduler=CallbackScheduler(self.ledger,resolve,self.flow,self.carrier,stop)
            extra={"transfer_runtime":runtime,"transfer_callbacks":callbacks,"callback_scheduler":scheduler}
            if callable(getattr(a,"callback_offer",None)):
                async def offer_loader(request,route):
                    if stop():raise PermissionError("Service stopped")
                    verified,peer=await self.carrier.read_active_callback_peer(request,route["digest"])
                    if verified!=route:raise PermissionError("Offer route changed")
                    offer=await a.callback_offer(request,verified,peer)
                    if stop():raise PermissionError("Service stopped")
                    if offer is None:return None
                    if not isinstance(offer,dict) or set(offer)!={"due_at","audio","approval_digest"}:
                        raise PermissionError("Exact approved offer required")
                    return {**offer,"peer":peer}
                extra["callback_offer_loader"]=offer_loader
            if callable(getattr(a,"speech_allowed",None)):
                async def speech_loader(request,route):
                    if stop() or await self.current()!=route:return False
                    return await a.speech_allowed(request,route) is True and not stop()
                extra["transfer_speech_loader"]=speech_loader
            if callable(getattr(a,"recording_handoff_allowed",None)):
                async def recording_loader(request,route):
                    if stop() or await self.current()!=route:return False
                    return await a.recording_handoff_allowed(request,route) is True and not stop()
                extra["transfer_recording_loader"]=recording_loader
            if callable(getattr(a,"escalation",None)):
                async def escalation_loader(request,route):
                    if stop() or await self.current()!=route:raise PermissionError("Escalation route changed")
                    bundle=await a.escalation(request,route)
                    if stop():raise PermissionError("Service stopped")
                    return bundle
                extra["transfer_escalation_loader"]=escalation_loader
        app=create_app(self.ledger,self.current,self.validator,lambda r:connection(r["ai_key"]),self.summary,
                       stop_check=stop,call_stop_check=self.ledger.end_requested,**extra)
        async def health(request):
            return JSONResponse(production_health(self.site,__version__,self.serving and not self.disabled()),headers={"Cache-Control":"no-store"})
        app.router.routes=[Route(HEALTH_PATH,health)]+[r for r in app.routes if r.path!=HEALTH_PATH]
        return app
    async def state(self):
        rows=await asyncio.to_thread(self.ledger.active_calls)
        # Never return carrier SID, credentials, peer hash or transcript on control path.
        active=[{"request":r["request"],"direction":r["direction"],"state":r["state"],"created":r["created"],
                 "end_requested":bool(r["end_requested"]),"bound":bool(r["sid"]),
                 "carrier_status":r["carrier_status"],"carrier_observed_at":r["carrier_observed_at"]} for r in rows]
        r=self.route or {}
        enabled=self.serving and not self.disabled() and bool(r)
        return {"site":self.site,"version":__version__,"live_enabled":enabled,"dispatch_available":enabled and not active and r["settings"]["outgoing"],
                "agent":r.get("agent"),"revision":r.get("revision"),"active":active,
                "stop_requested":stopped(self.private)}
    async def command(self,data):
        if not isinstance(data,dict):raise ValueError("Control object required")
        action=data.get("action")
        if action=="status" and set(data)=={"action"}:return await self.state()
        if action=="start" and set(data)=={"action","agent","revision","request","number","confirmation","contact_permission","charges_confirmed"}:
            if data["confirmation"]!="AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES" or data["contact_permission"] is not True or data["charges_confirmed"] is not True:
                raise PermissionError("Explicit call permission and charges required")
            if not self.serving:raise PermissionError("Media listener not ready")
            r=await self.current()
            if (r["agent"],r["revision"])!=(data["agent"],data["revision"]) or not permits(r["settings"],"outgoing",data["number"]):
                raise PermissionError("Exact saved route and approved destination required")
            # Bind the operator selection throughout the dispatch; do not silently use a newly saved agent.
            async def exact():
                latest=await self.current()
                if not self.serving or latest["digest"]!=r["digest"]:raise PermissionError("Route changed")
                return latest
            carrier=Carrier(self.ledger,exact,self.original)
            return await CallFlow(self.ledger,exact,self.validator).outgoing(data["request"],data["number"],data["confirmation"],carrier=carrier)
        if action=="end" and set(data)=={"action","request","confirmation"} and data["confirmation"]=="END_KNOWN_LIVE_CALL":
            await asyncio.to_thread(self.ledger.request_end,data["request"])
            return {"stop_requested":True,"carrier_termination_confirmed":False}
        raise PermissionError("Unknown or unapproved control action")
    async def handle(self,reader,writer):
        result={"confirmed":False,"reason":"Operation not confirmed; check history before retrying."}
        try:
            raw=await asyncio.wait_for(reader.readline(),3)
            if len(raw)>MAX or not raw.endswith(b"\n"):raise ValueError("Control message bound")
            result=await self.command(json.loads(raw))
        except Exception:pass
        try:
            writer.write(json.dumps(result,separators=(",",":")).encode()+b"\n")
            await writer.drain()
        finally:
            writer.close()
            with contextlib.suppress(Exception):await writer.wait_closed()
    async def monitor(self):
        refresh=0
        while True:
            try:
                if not stopped(self.private) and time.monotonic()>=refresh:
                    refresh=time.monotonic()+20
                    try:await self.current()
                    except Exception:pass
                for row in await asyncio.to_thread(self.ledger.active_calls):
                    if not row["sid"] or row["state"]=="reserved":continue
                    try:
                        original=await self.original(row["digest"])
                        age=time.time()-dt.datetime.fromisoformat(row["created"]).timestamp()
                        limit=original["settings"]["max_seconds"]+(25 if row["direction"]=="outgoing" else 0)
                        end=bool(row["end_requested"] or self.disabled() or age>=limit or (self.route and row["digest"]!=self.route["digest"]))
                        await self.carrier.reconcile(row["request"],hangup=end)
                    except Exception:pass
            except Exception:pass
            await asyncio.sleep(3)

def broker(private,site):
    bench=private.parents[2]
    python=bench/"env/bin/python"
    script=Path(__file__).resolve().with_name("live_route_broker.py")
    async def read():
        proc=await asyncio.create_subprocess_exec(str(python),str(script),"--sites",str(bench/"sites"),"--site",site,
                  stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
        try:
            raw,_=await asyncio.wait_for(proc.communicate(),4.5)
            if proc.returncode!=0 or len(raw)>65536:raise PermissionError("Authorized saved route unavailable")
            return json.loads(raw)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
    return read

async def serve(private,site,port):
    import uvicorn
    runtime=Production(private,site,broker(private,site))
    # An unapproved deployment never starts an active server or socket.
    await runtime.current()
    path=directory(private,True)/"control.sock"
    if os.path.lexists(path):raise RuntimeError("Existing control socket requires reviewed cleanup")
    old=os.umask(0o077)
    try:control=await asyncio.start_unix_server(runtime.handle,path=str(path),limit=MAX)
    finally:os.umask(old)
    os.chmod(path,0o600)
    task=None
    listen=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    try:
        listen.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        listen.bind(("127.0.0.1",port))
        listen.listen(128)
        server=uvicorn.Server(uvicorn.Config(runtime.app(),host="127.0.0.1",port=port,workers=1,
            proxy_headers=False,access_log=False,log_level="warning",ws_max_size=65536,timeout_graceful_shutdown=10))
        async def monitor_when_ready():
            while not server.started and not server.should_exit:await asyncio.sleep(.05)
            if not server.started:return
            runtime.serving=True
            await runtime.monitor()
        task=asyncio.create_task(monitor_when_ready())
        await server.serve(sockets=[listen])
    finally:
        runtime.serving=False
        control.close();await control.wait_closed()
        if task:
            task.cancel();await asyncio.gather(task,return_exceptions=True)
        listen.close()
        if os.path.lexists(path) and stat.S_ISSOCK(path.lstat().st_mode):path.unlink()
