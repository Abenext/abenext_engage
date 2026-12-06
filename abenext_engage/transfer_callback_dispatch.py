"""Internal once-only callback dispatcher, no scheduler hook or default admission.

Trusted resolver must return current independently approved route, verified
original peer and fresh permission to contact, and honor opt-outs. CallFlow
still enforces live entitlement, exact consent prompt, limits and carrier
reservation. No browser endpoint or implicit commercial activation.
"""
import asyncio
import hashlib
import hmac
import json
import time
from abenext_engage.live_call_ledger import REQUEST,Denied
from abenext_engage.live_artifact_crypto import seal,unseal
from abenext_engage.live_phone_policy import permits,valid_number

def _claim(ledger,request,route,peer):
    if not isinstance(request,str) or not REQUEST.fullmatch(request) or not valid_number(peer):
        raise Denied("Exact callback identity required")
    if route.get("authorized") is not True or not permits(route["settings"],"outgoing",peer) or peer==route["calling_number"]:
        raise Denied("Current authorized outgoing route required")
    now=time.time()
    with ledger.transaction() as db:
        row=db.execute("""SELECT h.payload,h.expires,a.digest,a.state,c.peer_hash,c.media_closed
            FROM live_transfer_history h JOIN attempts a ON h.request=a.request
            JOIN live_context c ON h.request=c.request WHERE h.request=?""",(request,)).fetchone()
        if (not row or row["expires"]<=now or row["state"]!="terminal" or row["media_closed"]!=1
                or row["digest"]!=route["digest"] or not hmac.compare_digest(row["peer_hash"],
                    hashlib.sha256((row["digest"]+peer).encode()).hexdigest())):
            raise Denied("Original closed parent and unchanged route required")
        data=json.loads(unseal(ledger.private,request,"transfer_history",row["payload"]))
        when=data.get("callback_due_at")
        if (data.get("callback_schedule_state")!="scheduled_review" or data["events"][-1]["event"]!="callback_accepted"
                or type(when) not in (int,float) or not when<=now<min(row["expires"],when+900)):
            raise Denied("No due callback within approved window")
        # Derive a stable opaque request ID for CallFlow's own duplicate gate.
        new_id=hashlib.sha256(("engage-callback:v1:"+request).encode()).hexdigest()[:32]
        data["callback_schedule_state"]="dispatch_claimed"
        data["callback_dispatch_id"]=new_id
        db.execute("UPDATE live_transfer_history SET payload=? WHERE request=?",
            (seal(ledger.private,request,"transfer_history",json.dumps(data,separators=(",",":")).encode()),request))
        return new_id

async def dispatch_due(ledger,request,resolve,flow,carrier):
    """Submit a due callback once; a crash/uncertainty remains claimed.

    resolve(request) must authenticate caller identity, fresh contact
    permission, non-revocation, route and scheduler authority independently.
    It returns {"authorized": True, "peer": E164, "route": approved_route}.
    No fallback to a guessed number or stale grant is allowed.
    """
    if not isinstance(request,str) or not REQUEST.fullmatch(request):
        raise Denied("Exact original request required")
    ctx=await asyncio.wait_for(resolve(request),5)
    if not isinstance(ctx,dict) or ctx.get("authorized") is not True:
        raise Denied("Fresh callback permission required")
    route=await flow.route()
    if route!=ctx.get("route"):raise Denied("Callback route mismatch")
    new_id=await asyncio.to_thread(_claim,ledger,request,route,ctx["peer"])
    try:
        fresh=await asyncio.wait_for(resolve(request),5)
        if fresh!=ctx or await flow.route()!=route:
            return {"submitted":False,"uncertain":True}
        # Existing call flow requires the exact same independently approved
        # route when invoking the carrier, and obtains new participant consent.
        async def guard():
            return await asyncio.wait_for(resolve(request),5)==ctx
        class GuardedCarrier:
            async def submit(self,request_id,expected_digest,**kw):
                if request_id!="out:"+new_id or expected_digest!=route["digest"]:
                    raise Denied("Exact claimed callback required")
                return await carrier.submit(request_id,expected_digest,dispatch_guard=guard,**kw)
        return await flow.outgoing(new_id,ctx["peer"],
            "AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES",carrier=GuardedCarrier(),expected_digest=route["digest"])
    except Exception:
        return {"submitted":False,"uncertain":True}
