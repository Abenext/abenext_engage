"""Production Twilio call adapter. Trusted service integration only.

No default route, credential storage, public endpoint, retry or entitlement.
The supplied admission loader must independently authorize the exact route.
"""
import asyncio
import base64
import json
import ssl
import urllib.error
import urllib.request
from urllib.parse import urlencode
from abenext_engage.provider_test_policy import NoRedirect
from abenext_engage.twilio_setup_policy import validate as credentials
from abenext_engage.live_phone_policy import validate,permits
from abenext_engage.live_call_ledger import CALL_SID,REQUEST,DIGEST,TERMINAL
from abenext_engage.live_media_service import origin

class Refused(Exception):
    """Twilio answered that it did not create this call."""

class Carrier:
    def __init__(self,ledger,load_authorized_route,load_original_route,*,opener=None,claim_call=None,purpose=None):
        self.ledger=ledger
        self.load=load_authorized_route
        self.original=load_original_route
        self.claim_call=claim_call
        self.purpose=purpose
        self.sent=set() # requests whose provider write has begun
        self.opener=opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))

    def _credentials(self,route):
        if route.get("authorized") is not True or not DIGEST.fullmatch(str(route.get("digest",""))):
            raise PermissionError("Independent route authorization required")
        return credentials(route["account_sid"],route["auth_token"],route["calling_number"])

    def _request(self,route,sid=None,form=None):
        c=self._credentials(route)
        if sid is not None and (not isinstance(sid,str) or not CALL_SID.fullmatch(sid)):
            raise ValueError("Exact call SID required")
        url="https://api.twilio.com/2010-04-01/Accounts/"+c["sid"]+"/Calls"+("/"+sid if sid else "")+".json"
        headers={"Authorization":"Basic "+base64.b64encode((c["sid"]+":"+c["token"]).encode("ascii")).decode("ascii"),
                 "Accept":"application/json","Accept-Encoding":"identity"}
        data=None
        if form is not None:
            data=urlencode(form).encode("ascii")
            headers["Content-Type"]="application/x-www-form-urlencoded"
        req=urllib.request.Request(url,data=data,headers=headers,method="POST" if data is not None else "GET")
        with self.opener.open(req,timeout=8) as response:
            raw=response.read(65537)
            if response.status not in (200,201) or len(raw)>65536:raise ValueError("Carrier response not confirmed")
            row=json.loads(raw)
        if (not isinstance(row,dict) or row.get("account_sid")!=c["sid"]
                or not CALL_SID.fullmatch(str(row.get("sid",""))) or (sid and row["sid"]!=sid)):
            raise ValueError("Carrier account or call identity mismatch")
        return row

    def _peer(self,route,row):
        number=route["calling_number"]
        if row.get("direction")=="inbound" and row.get("to")==number:
            return "incoming",row.get("from")
        if row.get("direction")=="outbound-api" and row.get("from")==number:
            return "outgoing",row.get("to")
        raise ValueError("Carrier number or direction mismatch")

    async def submit(self,request,expected_digest,**kw):
        """CallFlow is the only intended caller, after durable reservation."""
        route=await asyncio.wait_for(self.load(),9)
        self._credentials(route)
        if route["digest"]!=expected_digest or not REQUEST.fullmatch(request) or not request.startswith("out:"):
            raise PermissionError("Exact authorized reservation required")
        options=validate(route["settings"])
        number=kw.get("to")
        if not permits(options,"outgoing",number) or number==route["calling_number"]:
            raise PermissionError("Destination denied")
        from abenext_engage.live_call_flow import prompt,RING_SECONDS,STATUS
        expected={"to":number,"from_":route["calling_number"],"twiml":prompt(route,direction="outgoing"),"timeout":RING_SECONDS,
                  "time_limit":options["max_seconds"],"record":False,
                  "status_callback":origin(route["public_origin"])+STATUS,
                  "status_callback_method":"POST","status_callback_event":["completed"]}
        if kw!=expected:raise PermissionError("Exact consent and bounded carrier parameters required")
        # Claim the provider write exactly once, before any network I/O.
        await asyncio.to_thread(self.ledger.claim_dispatch,request,expected_digest,number)
        fresh=await asyncio.wait_for(self.load(),9)
        if fresh!=route:raise PermissionError("Route changed before provider write")
        form={"To":number,"From":route["calling_number"],"Twiml":kw["twiml"],"Timeout":RING_SECONDS,
              "TimeLimit":options["max_seconds"],"Record":"false","StatusCallback":kw["status_callback"],
              "StatusCallbackMethod":"POST","StatusCallbackEvent":"completed"}
        if self.claim_call is not None:
            await self.claim_call(request,"outgoing",expected_digest,number,self.purpose)
            await asyncio.to_thread(self.ledger.require_central_claim,request,expected_digest)
            fresh=await asyncio.wait_for(self.load(),9)
            if fresh!=route:raise PermissionError("Route changed after central claim")
        self.sent.add(request)
        try:row=await asyncio.to_thread(self._request,route,None,form)
        except urllib.error.HTTPError as exc:
            # 4xx: Twilio did not create a call. Anything else stays unknown.
            if not 400<=exc.code<500 or exc.code==408:raise
            from abenext_engage.call_problems import refused
            raise Refused(refused(exc.code,exc.read(4096))) from None
        if self._peer(route,row)!=("outgoing",number):raise ValueError("Carrier peer mismatch")
        return row["sid"]

    async def recover(self,request,created,*,now=None):
        """An outgoing call whose answer from Twilio was lost would block every later call.
        Find it in the account by time and number, or conclude that it never existed. Never dials."""
        import time
        from email.utils import parsedate_to_datetime
        if self.ledger.release_unsent(request):return "released"
        now=time.time() if now is None else now
        if now-created<180:return "waiting"
        lost=await asyncio.to_thread(self.ledger.lost_call,request)
        route=await asyncio.wait_for(self.original(lost["digest"]),9)
        c=self._credentials(route)
        def read():
            url="https://api.twilio.com/2010-04-01/Accounts/"+c["sid"]+"/Calls.json?"+urlencode({"From":c["calling_number"],"PageSize":100})
            req=urllib.request.Request(url,headers={"Authorization":"Basic "+base64.b64encode((c["sid"]+":"+c["token"]).encode("ascii")).decode("ascii"),
                                                    "Accept":"application/json","Accept-Encoding":"identity"})
            with self.opener.open(req,timeout=10) as response:
                raw=response.read(1048577)
                if response.status!=200 or len(raw)>1048576:raise ValueError("Carrier list not confirmed")
                return json.loads(raw)["calls"]
        rows=await asyncio.to_thread(read)
        times=[parsedate_to_datetime(r["date_created"]).timestamp() for r in rows]
        found=[r["sid"] for r,t in zip(rows,times) if created-60<=t<=created+180 and r.get("account_sid")==c["sid"]
               and r.get("direction")=="outbound-api" and self.ledger.is_peer(lost,r.get("to"))]
        if len(found)==1:
            self.ledger.adopt(request,found[0])
            return "found"
        if found or (len(rows)>=100 and min(times)>created-60):return "unknown"
        self.ledger.release_lost(request)
        return "released"

    async def reconcile(self,request,*,hangup=False):
        """Read or terminate only a known original bound call; never an arbitrary SID.

        The original-route loader is trusted and restricted to exact immutable
        snapshots for terminal operations. It must not grant new call admission.
        """
        if not isinstance(request,str) or not REQUEST.fullmatch(request) or type(hangup) is not bool:
            raise ValueError("Exact known request required")
        known=await asyncio.to_thread(self.ledger.bound_attempt,request)
        route=await asyncio.wait_for(self.original(known["digest"]),5)
        self._credentials(route)
        if route["digest"]!=known["digest"]:raise PermissionError("Original route unavailable")
        sid=known["sid"]
        async def read():
            row=await asyncio.to_thread(self._request,route,sid)
            direction,number=self._peer(route,row)
            matched=await asyncio.to_thread(self.ledger.matched_call,sid,route["digest"],number,direction)
            if matched["request"]!=request:raise PermissionError("Ledger call mismatch")
            return row
        row=await read()
        state=row.get("status")
        if hangup and state not in TERMINAL:
            if state not in ("queued","ringing","initiated","in-progress"):raise ValueError("Carrier state unknown")
            await asyncio.to_thread(self._request,route,sid,{"Status":"completed" if state=="in-progress" else "canceled"})
            row=await read()
            state=row.get("status")
        confirmed=state in TERMINAL
        if state in TERMINAL|{"queued","ringing","initiated","in-progress"}:
            value=row.get("duration")
            duration=int(value) if confirmed and isinstance(value,str) and value.isascii() and value.isdecimal() and len(value)<=5 and int(value)<=86400 else None
            await asyncio.to_thread(self.ledger.observe_carrier,request,sid,state,duration)
        if confirmed:await asyncio.to_thread(self.ledger.finish,request,sid,state)
        return {"carrier_status":state if state in TERMINAL|{"queued","ringing","initiated","in-progress"} else "unconfirmed",
                "carrier_termination_confirmed":confirmed,"stop_requested":hangup}
