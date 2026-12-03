"""Foreground one-shot outbound test launcher; explicit local authorization only."""
import argparse
import asyncio
import json
import secrets
import ssl
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.telephone_test_runtime import TestRuntime
from abenext_engage.telephone_test_carrier import Carrier
from abenext_engage.telephone_paths import TEST
from abenext_engage.live_call_ledger import TERMINAL
from abenext_engage.provider_test_policy import NoRedirect
from abenext_engage.gemini_telephone_session import connection,setup

PORT=18766

def proxy_probe(origin,nonce):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    with opener.open(origin+TEST.health,timeout=5) as response:
        if response.status!=200 or response.read(256).decode("ascii")!=nonce:
            raise ValueError("Test HTTPS proxy identity mismatch")
    for path in (TEST.incoming,TEST.consent,TEST.artifacts,TEST.status):
        req=urllib.request.Request(origin+path,data=b"CallSid=invalid",headers={"Content-Type":"application/x-www-form-urlencoded"},method="POST")
        try:
            with opener.open(req,timeout=5):raise ValueError("Unsigned callback accepted")
        except urllib.error.HTTPError as exc:
            code=exc.code;exc.close()
            if code!=403:raise ValueError("Expected protected test callback denial")

async def launch(private,site,data,run_call):
    import uvicorn
    from starlette.routing import Route
    from starlette.responses import PlainTextResponse
    from twilio.request_validator import RequestValidator
    from telephone_test_preflight import check
    from abenext_engage.live_runtime_policy import site_name
    site_name(site)
    if private.name!="private" or private.parent.name!=site or private.is_symlink():
        raise ValueError("Exact site-private directory required")
    c=data["carrier"];a=data["ai"];p=data["plan"]
    if p["direction"] not in ("incoming","outgoing"):raise ValueError("Exact direction required")
    setup(a["model"],a["voice"],a["language"])
    origin="https://"+site
    validator=RequestValidator(c["token"])
    route={"public_origin":origin,"account_sid":c["sid"],"calling_number":c["calling_number"],
           "model":a["model"],"voice":a["voice"],"language":a["language"]}
    expiry=min(time.time()+290,data["expires"]) if run_call else time.time()+290
    approval={"confirmation":"AUTHORIZE_ONE_FICTIONAL_TELEPHONE_TEST","expires":expiry,"route_fingerprint":data["fingerprint"]}
    runtime=TestRuntime(private,route,p,approval,lambda r:validator,lambda r:connection(a["key"]))
    if runtime.is_stopped() or (runtime.ledger.private/"attempt.reserved").exists():
        raise PermissionError("Test stopped or previous attempt needs reconciliation")
    runtime.admission_open=False
    nonce=secrets.token_hex(32)
    async def health(request):
        return PlainTextResponse(nonce,headers={"Cache-Control":"no-store"})
    runtime.app.router.routes=[Route(TEST.health,health)]+[r for r in runtime.app.routes if r.path!=TEST.health]
    server=uvicorn.Server(uvicorn.Config(runtime.app,host="127.0.0.1",port=PORT,proxy_headers=False,access_log=False,log_level="critical",ws_max_size=65536,timeout_graceful_shutdown=5))
    task=asyncio.create_task(server.serve())
    result={"proxy_verified":False,"provider_ready":False,"call_submitted":False,"carrier_termination_confirmed":False,"live_enabled":False}
    adapter=Carrier(c,p["number"],origin,p["seconds"],direction=p["direction"])
    request="out:"+secrets.token_hex(16)
    sid=None
    def row():
        if not runtime.ledger.path.exists():return None
        with runtime.ledger.transaction() as db:
            found=db.execute("SELECT request,sid,state,terminal,created FROM attempts WHERE digest=?",(runtime._route["digest"],)).fetchone()
            return dict(found) if found else None
    async def finish(status):
        if status in TERMINAL and sid:
            await asyncio.to_thread(runtime.ledger.finish,request,sid,status)
            result.update(carrier_termination_confirmed=True,carrier_status=status)
    try:
        async with asyncio.timeout(8):
            while not server.started:
                if task.done():raise RuntimeError("Test port unavailable")
                await asyncio.sleep(.05)
        await asyncio.to_thread(proxy_probe,origin,nonce)
        result["proxy_verified"]=True
        checks=await check({"carrier":c,"ai":a})
        result["provider_checks"]=checks
        result["provider_ready"]=all(checks.values())
        if not result["provider_ready"]:return result
        if p["direction"]=="incoming":
            result["inbound_route_verified"]=await asyncio.to_thread(adapter.inbound_route)
            if not result["inbound_route_verified"]:return result
        if not run_call:return result
        if server.should_exit or runtime.is_stopped():raise PermissionError("Test stopped")
        from abenext_engage.telephone_test_job_policy import exclusive
        exclusive(runtime.ledger.private/"ready.json",{"direction":p["direction"],"expires":runtime.expiry})
        runtime.admission_open=True
        if p["direction"]=="outgoing":
            attempt=await runtime.outgoing(request[4:],adapter.create)
            result["call_submitted"]=attempt.get("submitted") is True
        else:
            result["waiting_for_incoming"]=True
            wait_until=time.monotonic()+90
            while time.monotonic()<wait_until and not runtime.is_stopped() and not server.should_exit:
                stored=row()
                if stored and stored["sid"] and stored["state"]!="reserved":break
                await asyncio.sleep(.25)
        stored=row()
        if stored:request=stored["request"]
        sid=stored["sid"] if stored else None
        if p["direction"]=="incoming":result["incoming_received"]=bool(sid)
        if not sid:
            result["uncertain"]=(runtime.ledger.private/"attempt.reserved").exists()
            return result
        deadline=time.monotonic()+p["seconds"]+(30 if p["direction"]=="outgoing" else 0)
        while time.monotonic()<deadline and not runtime.is_stopped() and not server.should_exit:
            state=await adapter.fetch(sid)
            if state.get("status") in TERMINAL:
                await finish(state["status"]);break
            await asyncio.sleep(2)
        return result
    except Exception:
        result["error"]="Test not confirmed; inspect provider and protected attempt history."
        return result
    finally:
        runtime.admission_open=False
        if run_call and (runtime.ledger.private/"attempt.reserved").exists():
            runtime.stop()
            if not sid:
                stored=row()
                if stored:request=stored["request"];sid=stored["sid"]
            if sid and not result["carrier_termination_confirmed"]:
                try:
                    state=await adapter.hangup(sid)
                    await finish(state.get("status"))
                except Exception:pass
            if not result["carrier_termination_confirmed"]:
                result["uncertain"]=True
                try:runtime.ledger.uncertain(request)
                except Exception:pass
            if runtime.ledger.path.exists():
                try:result["history"]=runtime.ledger.history()
                except Exception:pass
        server.should_exit=True
        await asyncio.gather(task,return_exceptions=True)
        if run_call and runtime.ledger.path.exists():
            try:result["history"]=runtime.ledger.history()
            except Exception:pass

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--private",required=True,type=Path)
    p.add_argument("--site",required=True)
    p.add_argument("--run-authorized-test",action="store_true")
    a=p.parse_args()
    try:
        raw=sys.stdin.read(16385)
        if len(raw)>16384:raise ValueError("Payload bound")
        print(json.dumps(asyncio.run(launch(a.private,a.site,json.loads(raw),a.run_authorized_test))))
    except BaseException:
        print(json.dumps({"error":"Test runtime refused or interrupted; do not retry an uncertain attempt.","live_enabled":False}))
if __name__=="__main__":main()
