"""Production Twilio call adapter. Trusted service integration only.

No default route, credential storage, public endpoint, retry or entitlement.
The supplied admission loader must independently authorize the exact route.
"""
import asyncio
import base64
import json
import ssl
import urllib.request
from urllib.parse import urlencode
from abenext_engage.provider_test_policy import NoRedirect
from abenext_engage.twilio_setup_policy import validate as credentials
from abenext_engage.live_phone_policy import validate,permits
from abenext_engage.live_call_ledger import CALL_SID,REQUEST,DIGEST,TERMINAL
from abenext_engage.live_media_service import origin

class Carrier:
    def __init__(self,ledger,load_authorized_route,load_original_route,*,opener=None):
        self.ledger=ledger
        self.load=load_authorized_route
        self.original=load_original_route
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

    async def submit(self,request,expected_digest,*,dispatch_guard=None,**kw):
        """CallFlow is the only intended caller, after durable reservation."""
        route=await asyncio.wait_for(self.load(),5)
        self._credentials(route)
        if route["digest"]!=expected_digest or not REQUEST.fullmatch(request) or not request.startswith("out:"):
            raise PermissionError("Exact authorized reservation required")
        options=validate(route["settings"])
        number=kw.get("to")
        if not permits(options,"outgoing",number) or number==route["calling_number"]:
            raise PermissionError("Destination denied")
        from abenext_engage.live_call_flow import prompt,STATUS
        expected={"to":number,"from_":route["calling_number"],"twiml":prompt(route),"timeout":20,
                  "time_limit":options["max_seconds"],"record":False,
                  "status_callback":origin(route["public_origin"])+STATUS,
                  "status_callback_method":"POST","status_callback_event":["completed"]}
        if kw!=expected:raise PermissionError("Exact consent and bounded carrier parameters required")
        # Claim the provider write exactly once, before any network I/O.
        await asyncio.to_thread(self.ledger.claim_dispatch,request,expected_digest,number)
        fresh=await asyncio.wait_for(self.load(),5)
        if fresh!=route:raise PermissionError("Route changed before provider write")
        if dispatch_guard is not None:
            if await asyncio.wait_for(dispatch_guard(),5) is not True:raise PermissionError("Callback contact authorization changed before provider write")
        form={"To":number,"From":route["calling_number"],"Twiml":kw["twiml"],"Timeout":20,
              "TimeLimit":options["max_seconds"],"Record":"false","StatusCallback":kw["status_callback"],
              "StatusCallbackMethod":"POST","StatusCallbackEvent":"completed"}
        row=await asyncio.to_thread(self._request,route,None,form)
        if self._peer(route,row)!=("outgoing",number):raise ValueError("Carrier peer mismatch")
        return row["sid"]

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


    async def read_transfer_child(self,ctx,sid):
        """Authenticated read for a signed screening handler, never a dial."""
        from abenext_engage.transfer_child_screen import _identity
        from abenext_engage.transfer_carrier_plan import dial_plan
        _identity(ctx)
        if not isinstance(sid,str) or not CALL_SID.fullmatch(sid) or sid==ctx["parent_sid"]:
            raise ValueError("Exact child SID required")
        parent=await asyncio.to_thread(self.ledger.bound_attempt,ctx["request"])
        if parent["sid"]!=ctx["parent_sid"] or parent["digest"]!=ctx["digest"] or parent["state"]!="submitted":
            raise PermissionError("Matched active parent required")
        route=await asyncio.wait_for(self.load(),5)
        self._credentials(route)
        if (route["digest"]!=ctx["digest"] or route["account_sid"]!=ctx["account_sid"]
                or route["calling_number"]!=ctx["calling_number"] or route["public_origin"]!=ctx["public_origin"]):
            raise PermissionError("Exact current parent route required")
        plan=dial_plan(ctx["settings"],ctx["mapping"],ctx["mapping_digest"],ctx["indices"],
            public_origin=ctx["public_origin"],caller_id=ctx["calling_number"],
            remaining_seconds=ctx["remaining_seconds"],leg_limit=ctx["leg_limit"])
        row=await asyncio.to_thread(self._request,route,sid)
        if (row.get("parent_call_sid")!=ctx["parent_sid"] or row.get("direction")!="outbound-dial"
                or row.get("to") not in plan["targets"]):
            raise PermissionError("Child outside approved transfer group")
        return row


    async def redirect_transfer(self,load_transfer_context):
        """Internal once-only REST redirect, requiring independent bridge readiness.

        The supplied loader must verify transfer entitlement, quiesced exclusive
        parent audio ownership, deployed signed handlers, remaining lifetime
        and current stop/consent. No default loader or public caller is wired.
        REST response is submission evidence only, never bridge confirmation.
        """
        from abenext_engage.transfer_child_screen import claim_plan,_identity
        ctx=await asyncio.wait_for(load_transfer_context(),5)
        _identity(ctx)
        if ctx.get("bridge_ready") is not True or ctx.get("handlers_ready") is not True:
            raise PermissionError("Verified bridge and signed handlers required")
        route=await asyncio.wait_for(self.load(),5)
        self._credentials(route)
        if any(route[k]!=ctx[k] for k in ("digest","account_sid","calling_number","public_origin")):
            raise PermissionError("Exact route required")
        parent=await asyncio.to_thread(self.ledger.bound_attempt,ctx["request"])
        if parent["sid"]!=ctx["parent_sid"] or parent["state"]!="submitted" or parent["digest"]!=ctx["digest"]:
            raise PermissionError("Exact active parent required")
        row=await asyncio.to_thread(self._request,route,parent["sid"])
        direction,number=self._peer(route,row)
        matched=await asyncio.to_thread(self.ledger.matched_call,parent["sid"],route["digest"],number,direction)
        if matched["request"]!=ctx["request"] or row.get("status")!="in-progress":
            raise PermissionError("Parent not verified active")
        body=await asyncio.to_thread(claim_plan,self.ledger,ctx)
        # Durable claim precedes write. A failed or timed-out redirect must
        # be independently reconciled; never automatically retry.
        try:
            fresh=await asyncio.wait_for(load_transfer_context(),5)
            current=await asyncio.wait_for(self.load(),5)
            if fresh!=ctx or current!=route or await asyncio.to_thread(self.ledger.end_requested,ctx["request"]):
                raise PermissionError("Admission changed")
            result=await asyncio.to_thread(self._request,route,parent["sid"],{"Twiml":body})
            if self._peer(route,result)!=(direction,number) or result.get("status")!="in-progress":
                raise ValueError("Redirect outcome unconfirmed")
            return {"submitted":True,"bridge_confirmed":False}
        except Exception:
            return {"submitted":False,"uncertain":True,"bridge_confirmed":False}


    async def read_callback_peer(self,request):
        """Resolve a terminal original peer via fixed-origin authenticated GET.

        This is not contact permission. Caller must independently verify the
        accepted due request, current opt-out, charges and route authority.
        No plaintext number is stored in the callback history.
        """
        known=await asyncio.to_thread(self.ledger.bound_attempt,request)
        route=await asyncio.wait_for(self.load(),5)
        self._credentials(route)
        if known["state"]!="terminal" or route["digest"]!=known["digest"]:
            raise PermissionError("Original closed route required")
        row=await asyncio.to_thread(self._request,route,known["sid"])
        direction,number=self._peer(route,row)
        matched=await asyncio.to_thread(self.ledger.matched_call,known["sid"],route["digest"],number,direction)
        if (matched["request"]!=request or row.get("status") not in TERMINAL
                or not matched["media_closed"] or not permits(route["settings"],"outgoing",number)
                or number==route["calling_number"]):
            raise PermissionError("Original callback peer unavailable")
        return route,number


    async def read_active_callback_peer(self,request,expected_digest):
        """Authenticated original in-progress parent read for an offer, not a dial."""
        known=await asyncio.to_thread(self.ledger.bound_attempt,request)
        route=await asyncio.wait_for(self.load(),5)
        self._credentials(route)
        if (known["state"]!="submitted" or known["digest"]!=expected_digest
                or route["digest"]!=expected_digest):
            raise PermissionError("Exact active original route required")
        row=await asyncio.to_thread(self._request,route,known["sid"])
        direction,number=self._peer(route,row)
        matched=await asyncio.to_thread(self.ledger.matched_call,known["sid"],expected_digest,number,direction)
        if (matched["request"]!=request or row.get("status")!="in-progress"
                or matched["media_closed"] or not permits(route["settings"],"outgoing",number)
                or number==route["calling_number"] or await asyncio.to_thread(self.ledger.end_requested,request)):
            raise PermissionError("Active original callback peer unavailable")
        return route,number
