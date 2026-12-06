"""Internal durable transfer history, not an admission or carrier routing interface.

Only future trusted runtime code may append independently verified observations.
No whitelisted methods, provider I/O, simulated production events, or transcript
sharing. The parent call and original encrypted route must already exist.
"""
import datetime as dt
import json
import hashlib
import hmac
import math
import time
from abenext_engage.live_call_ledger import REQUEST,CALL_SID,DIGEST,Denied
from abenext_engage.live_phone_policy import validate, permits
from abenext_engage.live_artifact_crypto import seal,unseal
from abenext_engage.transfer_draft_policy import TRIGGERS

NEXT={
    "announcement_completed":{"ringing","unavailable","stopped"},
    "ringing":{"busy","no_answer","failed","uncertain","human_confirmed","stopped"},
    "busy":{"ringing","unavailable","stopped"},
    "no_answer":{"ringing","unavailable","stopped"},
    "failed":{"ringing","unavailable","stopped"},
    "unavailable":{"callback_offer_completed","stopped"},
    "callback_offer_completed":{"callback_accepted","callback_declined","stopped"},
}
MAX_EVENTS=24
CALLBACK_EVENTS={"callback_offer_completed","callback_accepted","callback_declined"}

def append_observation(ledger,request,sid,digest,reason,event,sequence,group_size=0):
    """Append a status-only observation from a trusted, authorized runtime.

    This primitive does not validate provider signatures or authorize a call.
    Those checks, human acceptance and authenticated playback completion must
    occur in the actual runtime before this method is called. An uncertain
    observation prohibits further automated attempts.
    """
    if not isinstance(event,str) or event in CALLBACK_EVENTS:
        raise Denied("Use the dedicated callback evidence interface")
    return _append(ledger,request,sid,digest,reason,event,sequence,group_size)

def record_callback_evidence(ledger,request,sid,digest,reason,sequence,peer,*,evidence,due_at=None):
    """Record a completed offer or separate affirmative/negative caller choice.

    Trusted runtime only: it must independently verify the actual caller,
    exact offer playback and explicit participant choice, current route
    authorization, and permission to offer a future call. Never pass model
    guesses, silence, transcript text or browser input as evidence.
    This records a status-only manual review request, not a scheduled call,
    dispatch authorization or contact permission for any later dial.
    """
    if not isinstance(evidence,str) or evidence not in CALLBACK_EVENTS or not isinstance(peer,str):
        raise Denied("Explicit authenticated callback evidence required")
    if due_at is not None and (evidence!="callback_offer_completed" or type(due_at) not in (int,float)
            or not math.isfinite(due_at)):
        raise Denied("Only the authenticated offer may specify an exact UTC due time")
    return _append(ledger,request,sid,digest,reason,evidence,sequence,0,callback_peer=peer,due_at=due_at)

def _append(ledger,request,sid,digest,reason,event,sequence,group_size,*,callback_peer=None,due_at=None):
    if (not isinstance(request,str) or not REQUEST.fullmatch(request)
            or not isinstance(sid,str) or not CALL_SID.fullmatch(sid)
            or not isinstance(digest,str) or not DIGEST.fullmatch(digest)
            or reason not in TRIGGERS or type(sequence) is not int
            or not 1<=sequence<=MAX_EVENTS or type(group_size) is not int
            or (event=="ringing" and not 1<=group_size<=10)
            or (event!="ringing" and group_size!=0)):
        raise Denied("Invalid transfer observation")
    now=time.time()
    with ledger.transaction() as db:
        parent=db.execute("""SELECT a.sid,a.digest,a.state,a.created,c.consent_stage,
            t.claimed,c.peer_hash,c.expires AS consent_expires,c.media_closed,
            e.request AS stop_request FROM attempts a
            JOIN live_context c ON a.request=c.request
            LEFT JOIN media_tickets t ON a.request=t.request
            LEFT JOIN live_end_requests e ON a.request=e.request
            WHERE a.request=?""",(request,)).fetchone()
        if (not parent or parent["sid"]!=sid or parent["digest"]!=digest
                or parent["state"] not in ("submitted","uncertain","terminal")
                or parent["consent_stage"]<1 or parent["claimed"]!=1):
            raise Denied("Matched consented parent call required")
        row=db.execute("SELECT expires,payload FROM live_transfer_history WHERE request=?",(request,)).fetchone()
        if row:
            expiry=row["expires"]
            if expiry<=now:raise Denied("Transfer history expired")
            data=json.loads(unseal(ledger.private,request,"transfer_history",row["payload"]))
            if data["reason"]!=reason:raise Denied("Transfer reason changed")
        else:
            original=db.execute("SELECT payload FROM live_route_archive WHERE digest=?",(digest,)).fetchone()
            if not original:raise Denied("Original route unavailable")
            route=json.loads(unseal(ledger.private,digest,"carrier_route",original["payload"]))
            if route.get("authorized") is not True or route.get("digest")!=digest:
                raise Denied("Original route identity mismatch")
            settings=validate(route["settings"])
            expiry=dt.datetime.fromisoformat(parent["created"]).timestamp()+settings["retention_days"]*86400
            if expiry<=now:raise Denied("Transfer history expired")
            data={"reason":reason,"events":[],"attempt_count":0}
        events=data["events"]
        observation={"event":event,"group_size":group_size}
        if event=="callback_offer_completed":
            observation["due_at"]=due_at
        if event in CALLBACK_EVENTS and not hmac.compare_digest(parent["peer_hash"],
                hashlib.sha256((digest+callback_peer).encode()).hexdigest()):
            raise Denied("Original callback peer mismatch")
        if sequence<=len(events):
            if all(events[sequence-1].get(k)==v for k,v in observation.items()):
                return False
            raise Denied("Conflicting transfer observation")
        if sequence!=len(events)+1:
            raise Denied("Out-of-order transfer observation")
        if not events:
            if event!="announcement_completed" or parent["state"]!="submitted" or parent["stop_request"]:
                raise Denied("Active parent and completed announcement required")
        elif event not in NEXT.get(events[-1]["event"],set()):
            raise Denied("Invalid transfer transition")
        if event=="ringing" and (parent["state"]!="submitted" or parent["stop_request"]
                or data["attempt_count"]+group_size>10):
            raise Denied("Transfer attempt unavailable")
        if event in CALLBACK_EVENTS:
            if (parent["state"]!="submitted" or parent["stop_request"]
                    or parent["media_closed"] or now>=parent["consent_expires"]
                    or not hmac.compare_digest(parent["peer_hash"],
                        hashlib.sha256((digest+callback_peer).encode()).hexdigest())):
                raise Denied("Active consented original peer required")
            original=db.execute("SELECT payload FROM live_route_archive WHERE digest=?",(digest,)).fetchone()
            if not original:raise Denied("Original route unavailable")
            route=json.loads(unseal(ledger.private,digest,"carrier_route",original["payload"]))
            if (route.get("authorized") is not True or route.get("digest")!=digest
                    or not permits(validate(route["settings"]),"outgoing",callback_peer)):
                raise Denied("Original peer is not eligible for callback review")
        if event=="callback_offer_completed" and due_at is not None:
            if not now+60<=due_at<expiry:
                raise Denied("Callback due time must be at least one minute ahead and before retention expiry")
            data["callback_due_at"]=due_at
        if event=="callback_accepted" and data.get("callback_due_at") is not None:
            if data["callback_due_at"]<=now:
                raise Denied("Callback offer time has expired")
            data["callback_schedule_state"]="scheduled_review"
        if event=="callback_declined":
            data.pop("callback_due_at",None)
        data["attempt_count"]+=group_size
        events.append({**observation,"observed_at":dt.datetime.fromtimestamp(now,dt.timezone.utc).isoformat()})
        payload=seal(ledger.private,request,"transfer_history",json.dumps(data,separators=(",",":")).encode())
        db.execute("INSERT OR REPLACE INTO live_transfer_history VALUES(?,?,?)",(request,expiry,payload))
        return True

def history_metadata(private,db,request,now):
    """Read status-only metadata through the existing administrator history path."""
    row=db.execute("SELECT payload FROM live_transfer_history WHERE request=? AND expires>?",(request,now)).fetchone()
    empty={"transfer_status":None,"transfer_attempt_count":None,"transfer_reason":None}
    if not row:return empty
    try:
        data=json.loads(unseal(private,request,"transfer_history",row["payload"]))
        return {"transfer_status":data["events"][-1]["event"],
                "transfer_attempt_count":data["attempt_count"],"transfer_reason":data["reason"],
                "callback_due_at":data.get("callback_due_at") if data.get("callback_schedule_state")=="scheduled_review" else None,
                "callback_schedule_state":data.get("callback_schedule_state")}
    except Exception:
        return {**empty,"transfer_status":"unavailable"}

def due_callback_reviews(ledger,*,now=None):
    """Read due status-only review requests. No contact resolution or dispatch.

    The current route, opt-out, fresh consent and independent authorization
    must be checked before any future dial. Retention bounds the scan.
    """
    now=time.time() if now is None else now
    if type(now) not in (int,float) or not math.isfinite(now):raise Denied("Valid UTC time required")
    with ledger.transaction() as db:
        rows=db.execute("""SELECT h.request,h.payload FROM live_transfer_history h
            JOIN attempts a ON h.request=a.request JOIN live_context c ON h.request=c.request
            WHERE h.expires>? AND a.state='terminal' AND c.media_closed=1
            ORDER BY h.request LIMIT 201""",(now,)).fetchall()
        if len(rows)>200:raise Denied("Review scan limit exceeded")
        due=[]
        for row in rows:
            data=json.loads(unseal(ledger.private,row["request"],"transfer_history",row["payload"]))
            when=data.get("callback_due_at")
            if (data.get("callback_schedule_state")=="scheduled_review" and
                    data["events"][-1]["event"]=="callback_accepted" and
                    type(when) in (int,float) and when<=now<when+900):
                due.append({"request":row["request"],"due_at":when,"state":"review_due"})
        return sorted(due,key=lambda x:(x["due_at"],x["request"]))
