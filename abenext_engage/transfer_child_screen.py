"""Internal signed child-call screening and durable one-use acceptance.

Not registered on the production ASGI app. The trusted integration must
supply a fresh separately authorized transfer context, exclusive parent
ownership and authenticated carrier reads. Never infer a bridge from consent.
"""
import asyncio
import hashlib
import json
import re
import time
from xml.etree.ElementTree import Element,SubElement,tostring
from abenext_engage.inbound_policy import decode_form
from abenext_engage.live_call_ledger import CALL_SID,DIGEST,REQUEST,Denied
from abenext_engage.live_artifact_crypto import seal,unseal
from abenext_engage.live_media_service import origin
from abenext_engage.transfer_carrier_plan import dial_plan

SCREEN="/engage-live/transfer-screen"
CHOICE="/engage-live/transfer-screen-choice"

def _table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS live_transfer_screen(
        request TEXT NOT NULL, sequence INTEGER NOT NULL, expires REAL NOT NULL,
        payload BLOB NOT NULL, PRIMARY KEY(request,sequence))""")

def _identity(ctx):
    if (not isinstance(ctx,dict) or ctx.get("transfer_authorized") is not True
            or not isinstance(ctx.get("request"),str) or not REQUEST.fullmatch(ctx["request"])
            or not isinstance(ctx.get("parent_sid"),str) or not CALL_SID.fullmatch(ctx["parent_sid"])
            or not isinstance(ctx.get("digest"),str) or not DIGEST.fullmatch(ctx["digest"])
            or not isinstance(ctx.get("account_sid"),str) or not re.fullmatch(r"AC[0-9a-fA-F]{32}",ctx["account_sid"])
            or type(ctx.get("sequence")) is not int or not 2<=ctx["sequence"]<=24):
        raise Denied("Current separately authorized transfer required")
    return ctx["request"],ctx["sequence"]

def _key(sequence):
    return "transfer_screen_"+str(sequence)

def _parent(db,ctx):
    row=db.execute("""SELECT a.sid,a.digest,a.state,c.consent_stage,c.media_closed,c.expires,
        t.claimed,e.request AS stop_request FROM attempts a JOIN live_context c ON a.request=c.request
        JOIN media_tickets t ON a.request=t.request LEFT JOIN live_end_requests e ON a.request=e.request
        WHERE a.request=?""",(ctx["request"],)).fetchone()
    if (not row or row["sid"]!=ctx["parent_sid"] or row["digest"]!=ctx["digest"]
            or row["state"]!="submitted" or row["consent_stage"]<1 or row["media_closed"]
            or row["claimed"]!=1 or row["stop_request"] or row["expires"]<=time.time()):
        raise Denied("Active consented parent required")
    return row

def _history(ledger,db,ctx):
    row=db.execute("SELECT expires,payload FROM live_transfer_history WHERE request=?",(ctx["request"],)).fetchone()
    if not row or row["expires"]<=time.time():raise Denied("Transfer reservation unavailable")
    data=json.loads(unseal(ledger.private,ctx["request"],"transfer_history",row["payload"]))
    if len(data["events"])!=ctx["sequence"] or data["events"][-1]["event"]!="ringing":
        raise Denied("Exact unresolved ringing reservation required")
    return row,data["events"][-1]["group_size"]

def _plan(ctx):
    return dial_plan(ctx["settings"],ctx["mapping"],ctx["mapping_digest"],ctx["indices"],
        public_origin=ctx["public_origin"],caller_id=ctx["calling_number"],
        remaining_seconds=ctx["remaining_seconds"],leg_limit=ctx["leg_limit"])

def _fingerprint(ctx,targets):
    # Remaining time can decrease; immutable route, group and destination cannot change.
    return hashlib.sha256(json.dumps([ctx["parent_sid"],ctx["digest"],ctx["account_sid"],
        origin(ctx["public_origin"]),ctx["calling_number"],ctx["mapping_digest"],
        list(ctx["indices"]),list(targets)],separators=(",",":")).encode()).hexdigest()

def claim_plan(ledger,ctx):
    """Reserve one exact TwiML delivery before a future provider write.

    Repeated or crashed claims never return TwiML again. Caller must recheck
    fresh admission immediately before delivery and reconcile uncertainty.
    """
    request,seq=_identity(ctx)
    plan=_plan(ctx)
    with ledger.transaction() as db:
        parent=_parent(db,ctx)
        row,size=_history(ledger,db,ctx)
        if size!=len(plan["targets"]):raise Denied("Reserved leg count mismatch")
        _table(db)
        if db.execute("SELECT 1 FROM live_transfer_screen WHERE request=? AND sequence=?",(request,seq)).fetchone():
            raise Denied("Transfer delivery already claimed; no retry")
        data={"fingerprint":_fingerprint(ctx,plan["targets"]),"targets":list(plan["targets"]),
              "children":{},"accepted_sid":None}
        payload=seal(ledger.private,request,_key(seq),json.dumps(data,separators=(",",":")).encode())
        db.execute("INSERT INTO live_transfer_screen VALUES(?,?,?,?)",(request,seq,min(row["expires"],parent["expires"],time.time()+ctx["remaining_seconds"]),payload))
    return plan["twiml"]

def _screen(ledger,ctx,child,*,digits=None,choice=False):
    request,seq=_identity(ctx)
    plan=_plan(ctx)
    sid=child.get("sid")
    target=child.get("to")
    if (not isinstance(sid,str) or not CALL_SID.fullmatch(sid) or sid==ctx["parent_sid"]
            or child.get("account_sid")!=ctx["account_sid"] or child.get("parent_call_sid")!=ctx["parent_sid"]
            or child.get("direction")!="outbound-dial" or target not in plan["targets"]
            or child.get("status")!="in-progress"):
        raise Denied("Authenticated expected child required")
    with ledger.transaction() as db:
        _parent(db,ctx)
        _history(ledger,db,ctx)
        _table(db)
        row=db.execute("SELECT expires,payload FROM live_transfer_screen WHERE request=? AND sequence=?",(request,seq)).fetchone()
        if not row or row["expires"]<=time.time():raise Denied("Child screening claim unavailable")
        data=json.loads(unseal(ledger.private,request,_key(seq),row["payload"]))
        if data["fingerprint"]!=_fingerprint(ctx,plan["targets"]):raise Denied("Transfer mapping changed")
        children=data["children"]
        if any(k!=sid and v["target"]==target for k,v in children.items()):
            raise Denied("Unexpected duplicate child destination")
        if data["accepted_sid"] is not None:raise Denied("Representative already accepted; no replay")
        if choice:
            if sid not in children or children[sid]!={"target":target,"state":"prompted"}:
                raise Denied("Exact preceding screen prompt required")
            accepted=digits=="1"
            children[sid]["state"]="accepted" if accepted else "declined"
            if accepted:data["accepted_sid"]=sid
        else:
            if sid in children:raise Denied("Screen prompt already issued")
            children[sid]={"target":target,"state":"prompted"}
            accepted=False
        payload=seal(ledger.private,request,_key(seq),json.dumps(data,separators=(",",":")).encode())
        db.execute("UPDATE live_transfer_screen SET payload=? WHERE request=? AND sequence=?",(payload,request,seq))
        return accepted

def _reply(ctx,choice,accepted=False):
    root=Element("Response")
    if not choice:
        gather=SubElement(root,"Gather",input="dtmf",numDigits="1",timeout="5",
            action=origin(ctx["public_origin"])+CHOICE,method="POST",actionOnEmptyResult="true")
        SubElement(gather,"Say").text="An AI assistant is transferring a caller. Press one to accept, or hang up to decline."
        SubElement(root,"Hangup")
    elif not accepted:
        SubElement(root,"Hangup")
    # Empty successful whisper response allows Twilio to continue Dial.
    # It is not evidence that Twilio actually bridged the parent.
    return tostring(root,encoding="unicode")

async def signed_screen(ledger,load_context,validator_factory,read_child,path,raw,signature):
    """Internal handler, no route registration. read_child is authenticated GET.

    Context lookup is trusted, not derived from arbitrary callback fields.
    Reject stale/replayed callbacks. The runtime must separately reconcile
    actual bridge ownership before reporting human_confirmed.
    """
    if path not in (SCREEN,CHOICE):raise Denied("Unknown screening path")
    ctx=await asyncio.wait_for(load_context(),5)
    _identity(ctx)
    form=decode_form(raw)
    if (not isinstance(signature,str) or not 1<=len(signature)<=128
            or not validator_factory(ctx).validate(origin(ctx["public_origin"])+path,form,signature)
            or form.get("AccountSid")!=ctx["account_sid"] or not CALL_SID.fullmatch(form.get("CallSid",""))):
        raise Denied("Invalid signed child callback")
    child=await asyncio.wait_for(read_child(ctx,form["CallSid"]),8)
    if not isinstance(child,dict) or child.get("sid")!=form["CallSid"]:
        raise Denied("Child read mismatch")
    current=await asyncio.wait_for(load_context(),5)
    if current!=ctx:raise Denied("Transfer admission changed")
    accepted=await asyncio.to_thread(_screen,ledger,ctx,child,digits=form.get("Digits"),choice=path==CHOICE)
    return _reply(ctx,path==CHOICE,accepted)

def accepted_child(ledger,ctx):
    """Return a screened SID for subsequent independent bridge reconciliation."""
    request,seq=_identity(ctx)
    with ledger.transaction() as db:
        _table(db)
        row=db.execute("SELECT expires,payload FROM live_transfer_screen WHERE request=? AND sequence=?",(request,seq)).fetchone()
        if not row or row["expires"]<=time.time():return None
        data=json.loads(unseal(ledger.private,request,_key(seq),row["payload"]))
        if data["fingerprint"]!=_fingerprint(ctx,_plan(ctx)["targets"]):raise Denied("Transfer mapping changed")
        return data["accepted_sid"]

def purge_screen(ledger,*,now=None):
    """Erase expired screening payloads; no reauthorization or new claim."""
    now=time.time() if now is None else now
    with ledger.transaction() as db:
        _table(db)
        # Preserve the primary-key claim tombstone until the matching transfer
        # history itself has been purged; never permit reissue on expiration.
        db.execute("UPDATE live_transfer_screen SET payload=? WHERE expires<=?",(b"",now))
        db.execute("""DELETE FROM live_transfer_screen WHERE expires<=?
            AND request NOT IN (SELECT request FROM live_transfer_history)""",(now,))
