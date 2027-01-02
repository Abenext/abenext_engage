"""Actual production service integration; explicit startup and signed entitlement.

Existing /engage-live ingress only. GUI calls private Unix control socket.
No public dispatch endpoint, no automatic call creation, no fallback grant.
"""
import asyncio
import contextlib
import datetime as dt
import json
import logging
import os
import stat
import socket
import time
from abenext_engage import __version__
from pathlib import Path
from abenext_engage.live_admission import stopped
from abenext_engage.live_carrier import Carrier
from abenext_engage.live_call_flow import CallFlow,RING_SECONDS
from abenext_engage.live_call_ledger import Ledger,REQUEST
from abenext_engage.live_control import directory,MAX
from abenext_engage.live_media_service import create_app
from abenext_engage.gemini_telephone_session import connection
from abenext_engage.live_phone_policy import permits

# The monitor confirms the route every 30 seconds; each confirmation is valid for 120.
RECENT=100

class Production:
    def __init__(self,private,site,source,*,claim_call=None,follow_ups=None):
        self.private=Path(private)
        self.site=site
        self.source=source
        self.claim_call=claim_call
        self.follow_ups=follow_ups
        self.ledger=Ledger(private)
        self.route=None
        self.expiry=0
        self.loaded=0
        self.problem=None
        self.serving=False
        self.refresh_lock=asyncio.Lock()
        self.carrier=Carrier(self.ledger,self.current,self.original,claim_call=self.claim_call)
        self.flow=CallFlow(self.ledger,self.current,self.validator,claim_call=self.claim_call)
    def disabled(self):
        return stopped(self.private) or time.time()>=self.expiry
    async def current(self):
        if stopped(self.private):raise PermissionError("Operator stop requested")
        async with self.refresh_lock:
            try:
                response=await self.source()
                route=response["route"];expiry=response["expires"]
                if route.get("authorization_mode","central")!="central" or route.get("authorized") is not True or route["public_origin"]!="https://"+self.site or not time.time()<expiry<=time.time()+300 or stopped(self.private):
                    raise PermissionError("Verified exact short-lived route required")
                await asyncio.to_thread(self.ledger.archive_route,route)
                self.route=route;self.expiry=expiry;self.loaded=time.monotonic()
                return dict(route)
            except TimeoutError:
                # A slow server is not a refusal: the last confirmation stays good until its own end.
                raise
            except Exception:
                self.expiry=0
                raise
    async def recent(self):
        """The route the monitor confirmed moments ago, so a caller does not wait for a new check.
        Just before Twilio is asked to dial, the licence claim checks the route once more by itself;
        a stop or a switched-off site ends this at once."""
        if self.route and time.time()<self.expiry and time.monotonic()-self.loaded<=RECENT and not stopped(self.private):
            return dict(self.route)
        return await self.current()
    def note(self,code):
        self.problem={"code":code,"at":int(time.time())} if code else None
    async def original(self,digest):
        return await asyncio.to_thread(self.ledger.original_route,digest)
    def validator(self,route):
        from twilio.request_validator import RequestValidator
        return RequestValidator(route["auth_token"])
    async def summary(self,route,transcript,*,request):
        # The bench broker reads the exact reserved transcript from local encrypted
        # storage and obtains the central grant before provider access.
        bench=self.private.parents[2]
        script=Path(__file__).resolve().with_name("live_route_broker.py")
        proc=await asyncio.create_subprocess_exec(str(bench/"env/bin/python"),str(script),"--sites",str(bench/"sites"),"--site",self.site,"--summarize",stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
        try:
            raw,_=await asyncio.wait_for(proc.communicate(json.dumps({"request":request,"route_digest":route["digest"]}).encode()),45)
            if proc.returncode!=0 or len(raw)>32768:raise PermissionError("Licensed summary not confirmed")
            result=json.loads(raw)
            if result.get("verified") is not True:raise ValueError("Summary not confirmed")
            return result["answer"]
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
    def app(self):
        from starlette.responses import JSONResponse
        from starlette.routing import Route
        from abenext_engage.live_runtime_policy import HEALTH_PATH,production_health
        app=create_app(self.ledger,self.recent,self.validator,lambda r:connection(r["ai_key"]),self.summary,
                       stop_check=lambda: not self.serving or self.disabled(),call_stop_check=self.ledger.end_requested,claim_call=self.claim_call,licensed_summary=True,on_problem=self.note)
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
                "authorization_mode":r.get("authorization_mode","central") if enabled else None,
                "problem":self.problem,"stop_requested":stopped(self.private)}
    async def command(self,data):
        if not isinstance(data,dict):raise ValueError("Control object required")
        action=data.get("action")
        if action=="status" and set(data)=={"action"}:return await self.state()
        base={"action","agent","revision","request","number","confirmation","contact_permission","charges_confirmed"}
        scheduled=action=="scheduled_callback" and set(data)==base|{"route_digest","purpose"}
        if (action=="start" and set(data)==base) or scheduled:
            if data["confirmation"]!="AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES" or data["contact_permission"] is not True or data["charges_confirmed"] is not True:
                raise PermissionError("Explicit call permission and charges required")
            if not self.serving:raise PermissionError("Media listener not ready")
            r=await self.recent()
            if (r["agent"],r["revision"])!=(data["agent"],data["revision"]) or not permits(r["settings"],"outgoing",data["number"]):
                raise PermissionError("Exact saved route and approved destination required")
            from abenext_engage.execution_policy import callback_route_allowed,callback_number_policy
            if scheduled and (r["digest"]!=data["route_digest"] or not callback_route_allowed(r) or not callback_number_policy(r)):
                raise PermissionError("Exact approved callback route required")
            # Bind the operator selection throughout the dispatch; do not silently use a newly saved agent.
            async def exact():
                latest=await self.recent()
                if not self.serving or latest["digest"]!=r["digest"] or (scheduled and not callback_route_allowed(latest)):raise PermissionError("Route changed")
                return latest
            carrier=Carrier(self.ledger,exact,self.original,claim_call=self.claim_call,purpose=data.get("purpose"))
            return await CallFlow(self.ledger,exact,self.validator).outgoing(data["request"],data["number"],data["confirmation"],carrier=carrier,**({"purpose":data["purpose"]} if scheduled else {}))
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
    async def planned_calls(self):
        """Looks for due follow-up calls every minute, so that they do not wait for the site's scheduler.
        The scheduler may do the same: a lock and the saved state of each call keep it to one call."""
        while True:
            if self.serving and not self.disabled() and self.follow_ups:
                try:await self.follow_ups()
                except Exception as exc:logging.getLogger("uvicorn.error").warning("Engage follow-ups not checked: %s",type(exc).__name__)
            await asyncio.sleep(60)
    async def monitor(self):
        refresh=search=0
        while True:
            try:
                if not stopped(self.private) and time.monotonic()>=refresh:
                    refresh=time.monotonic()+30
                    try:await self.current()
                    except TimeoutError:refresh=time.monotonic()+3 # try again well before the confirmation ends
                    except Exception:pass
                for row in await asyncio.to_thread(self.ledger.active_calls):
                    if not row["sid"]:
                        created=dt.datetime.fromisoformat(row["created"]).timestamp()
                        if row["direction"]=="outgoing" and time.time()-created>60 and time.monotonic()>=search:
                            search=time.monotonic()+30
                            try:await self.carrier.recover(row["request"],created)
                            except Exception as exc:logging.getLogger("uvicorn.error").warning("Engage lost call not settled: %s",type(exc).__name__)
                        continue
                    if row["state"]=="reserved":continue
                    try:
                        original=await self.original(row["digest"])
                        age=time.time()-dt.datetime.fromisoformat(row["created"]).timestamp()
                        limit=original["settings"]["max_seconds"]+(RING_SECONDS+5 if row["direction"]=="outgoing" else 0)
                        end=bool(row["end_requested"] or self.disabled() or age>=limit or (self.route and row["digest"]!=self.route["digest"]))
                        await self.carrier.reconcile(row["request"],hangup=end)
                    except Exception:pass
            except Exception:pass
            await asyncio.sleep(3)

def broker(private,site,*,standby=False):
    bench=private.parents[2]
    python=bench/"env/bin/python"
    script=Path(__file__).resolve().with_name("live_route_broker.py")
    async def read():
        proc=await asyncio.create_subprocess_exec(str(python),str(script),"--sites",str(bench/"sites"),"--site",site,*(["--local-standby"] if standby else []),
                  stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
        try:
            raw,_=await asyncio.wait_for(proc.communicate(),20)
            if proc.returncode!=0 or len(raw)>524288:raise PermissionError("Authorized saved route unavailable")
            return json.loads(raw)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
    return read

async def serve(private,site,port,*,standby=False,central_standby=False):
    import uvicorn
    source=broker(private,site,**({"standby":True} if standby else {}))
    if standby:raise PermissionError("Local licensing authority retired; use central v2")
    async def claim_call(request,direction,route_digest,number,purpose):
        bench=private.parents[2]
        script=Path(__file__).resolve().with_name("live_route_broker.py")
        proc=await asyncio.create_subprocess_exec(str(bench/"env/bin/python"),str(script),"--sites",str(bench/"sites"),"--site",site,"--claim-call",stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
        try:
            raw,_=await asyncio.wait_for(proc.communicate(json.dumps({"request":request,"direction":direction,"route_digest":route_digest,"number":number,"purpose":purpose}).encode()),20)
            if proc.returncode!=0 or len(raw)>4096 or json.loads(raw).get("claimed") is not True:raise PermissionError("Central call grant not confirmed")
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()

    async def follow_ups():
        bench=private.parents[2]
        script=Path(__file__).resolve().with_name("live_route_broker.py")
        proc=await asyncio.create_subprocess_exec(str(bench/"env/bin/python"),str(script),"--sites",str(bench/"sites"),"--site",site,"--follow-ups",stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
        # Never stopped half way: it may just have asked for a call.
        await proc.communicate()
        if proc.returncode!=0:raise RuntimeError("not completed")

    if standby and central_standby:raise PermissionError("Choose one standby mode")
    if standby:
        if site!="abenext.com":raise PermissionError("Standby is restricted to the owner site")
        async def local_source():
            result=await source()
            if result["route"].get("authorization_mode")!="local-owner":raise PermissionError("Standalone authorization required")
            return result
        runtime=Production(private,site,local_source)
    elif central_standby:
        async def central_source():
            result=await source()
            if result["route"].get("authorization_mode")!="central":raise PermissionError("Central signed authorization required")
            return result
        runtime=Production(private,site,central_source,claim_call=claim_call,follow_ups=follow_ups)
    else:
        runtime=Production(private,site,source,claim_call=claim_call,follow_ups=follow_ups)
        # Default production startup still requires current authorization.
        await runtime.current()
    path=directory(private,True)/"control.sock"
    from abenext_engage.live_control import clear_stale
    clear_stale(path)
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
            await asyncio.gather(runtime.monitor(),runtime.planned_calls())
        task=asyncio.create_task(monitor_when_ready())
        await server.serve(sockets=[listen])
    finally:
        runtime.serving=False
        control.close();await control.wait_closed()
        if task:
            task.cancel();await asyncio.gather(task,return_exceptions=True)
        listen.close()
        if os.path.lexists(path) and stat.S_ISSOCK(path.lstat().st_mode):path.unlink()
