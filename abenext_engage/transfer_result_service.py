"""Opt-in signed transfer callback handlers, not an entitlement or media owner.

A production integration must supply an independently approved active parent
context and exact carrier reads. No default loader, no automatic resume,
no provider write, no public registration without explicit injection.
"""
import asyncio
import json
import time
from abenext_engage.inbound_policy import decode_form
from abenext_engage.live_call_ledger import CALL_SID,Denied,TERMINAL
from abenext_engage.live_artifact_crypto import seal,unseal
from abenext_engage.live_media_service import origin
from abenext_engage.transfer_child_screen import (
    SCREEN,CHOICE,signed_screen,_identity,_parent,_history,_plan,_fingerprint,_table,_key)
from abenext_engage.transfer_carrier_plan import reconcile_group
from abenext_engage.transfer_history import append_observation
from abenext_engage.live_call_flow import hangup

CHILD="/engage-live/transfer-child"
RESULT="/engage-live/transfer-result"
PATHS=(SCREEN,CHOICE,CHILD,RESULT)
ACTIVE={"queued","initiated","ringing","in-progress"}

def _state(ledger,db,ctx):
    request,seq=_identity(ctx)
    _parent(db,ctx)
    history,_=_history(ledger,db,ctx)
    _table(db)
    row=db.execute("SELECT expires,payload FROM live_transfer_screen WHERE request=? AND sequence=?",(request,seq)).fetchone()
    if not row or row["expires"]<=time.time():raise Denied("Unexpired delivery claim required")
    data=json.loads(unseal(ledger.private,request,_key(seq),row["payload"]))
    if data["fingerprint"]!=_fingerprint(ctx,_plan(ctx)["targets"]):
        raise Denied("Transfer configuration changed")
    return data,history

def _child_identity(ctx,row,sid):
    if (not isinstance(row,dict) or row.get("sid")!=sid
            or not isinstance(sid,str) or not CALL_SID.fullmatch(sid) or sid==ctx["parent_sid"]
            or row.get("parent_call_sid")!=ctx["parent_sid"] or row.get("account_sid")!=ctx["account_sid"]
            or row.get("direction")!="outbound-dial" or row.get("to") not in _plan(ctx)["targets"]
            or row.get("status") not in ACTIVE|TERMINAL):
        raise Denied("Exact authenticated child required")

def observe_child(ledger,ctx,row):
    """Record matched SID/target from an independent read, not webhook status."""
    sid=row.get("sid")
    _child_identity(ctx,row,sid)
    request,seq=_identity(ctx)
    with ledger.transaction() as db:
        data,_=_state(ledger,db,ctx)
        known=data.setdefault("observed",{})
        target=row["to"]
        # Screen evidence and observation evidence cannot disagree.
        for table in (known,data["children"]):
            if any(k!=sid and v["target"]==target for k,v in table.items()):
                raise Denied("Unexpected duplicate child identity")
            if sid in table and table[sid]["target"]!=target:
                raise Denied("Child target changed")
        prior=known.get(sid)
        if prior and prior["status"] in TERMINAL:
            if prior["status"]!=row["status"]:raise Denied("Conflicting terminal child evidence")
            return False
        if prior and prior["status"]==row["status"]:return False
        known[sid]={"target":target,"status":row["status"]}
        payload=seal(ledger.private,request,_key(seq),json.dumps(data,separators=(",",":")).encode())
        db.execute("UPDATE live_transfer_screen SET payload=? WHERE request=? AND sequence=?",(payload,request,seq))
        return True

def snapshot(ledger,ctx):
    with ledger.transaction() as db:
        data,history=_state(ledger,db,ctx)
        ids=set(data.get("observed",{}))|set(data["children"])
        if len(ids)>len(data["targets"]):raise Denied("Child identity limit exceeded")
        reason=json.loads(unseal(ledger.private,ctx["request"],"transfer_history",history["payload"]))["reason"]
        return tuple(sorted(ids)),data["accepted_sid"],tuple(data["targets"]),reason

def final_outcome(ctx,targets,rows,accepted,form):
    """Conservative Dial-action result, with terminal carrier read evidence.

    Successful bridge evidence refers to a completed human conversation,
    not an in-progress bridge. Missing/unmatched siblings remain uncertain.
    """
    if len(rows)!=len(targets) or any(r.get("status") not in TERMINAL for r in rows):
        return "uncertain"
    if form.get("DialBridged")=="true":
        if (not accepted or accepted!=form.get("DialCallSid") or form.get("DialCallStatus")!="completed"):
            return "uncertain"
        # Reuse exact identity reconciliation with the confirmed winner
        # projected to its earlier connected state, not a new live status.
        adjusted=[{**r,"status":"in-progress"} if r["sid"]==accepted and r["status"]=="completed" else r for r in rows]
        return reconcile_group(ctx["parent_sid"],ctx["account_sid"],targets,adjusted,
            accepted_sid=accepted,bridge_sid=accepted)
    if form.get("DialBridged")!="false" or accepted:
        return "uncertain"
    if form.get("DialCallStatus") not in ("busy","no-answer","failed","canceled"):
        return "uncertain"
    return reconcile_group(ctx["parent_sid"],ctx["account_sid"],targets,rows)

class TransferCallbacks:
    def __init__(self,ledger,load_context,validator_factory,read_child,*,resume=None):
        self.ledger=ledger;self.load=load_context;self.validator=validator_factory;self.read=read_child;self.resume=resume
    async def handle(self,path,raw,signature):
        if path in (SCREEN,CHOICE):
            return await signed_screen(self.ledger,self.load,self.validator,self.read,path,raw,signature)
        if path not in (CHILD,RESULT):raise Denied("Unknown transfer callback")
        ctx=await asyncio.wait_for(self.load(),5)
        _identity(ctx)
        form=decode_form(raw)
        sid=form.get("CallSid","")
        if (not isinstance(signature,str) or not 1<=len(signature)<=128
                or not self.validator(ctx).validate(origin(ctx["public_origin"])+path,form,signature)
                or form.get("AccountSid")!=ctx["account_sid"] or not CALL_SID.fullmatch(sid)):
            raise Denied("Invalid signed transfer callback")
        if path==CHILD:
            if form.get("ParentCallSid")!=ctx["parent_sid"]:raise Denied("Parent identity mismatch")
            row=await asyncio.wait_for(self.read(ctx,sid),8)
            _child_identity(ctx,row,sid)
            if await asyncio.wait_for(self.load(),5)!=ctx:raise Denied("Admission changed")
            await asyncio.to_thread(observe_child,self.ledger,ctx,row)
            return None
        if sid!=ctx["parent_sid"]:raise Denied("Parent identity mismatch")
        ids,accepted,targets,reason=await asyncio.to_thread(snapshot,self.ledger,ctx)
        # An action may identify a child before its async callback arrives.
        # Never allow this to exceed the exact reserved group.
        action_sid=form.get("DialCallSid")
        if action_sid:
            if not CALL_SID.fullmatch(action_sid):raise Denied("Invalid action child")
            ids=tuple(sorted(set(ids)|{action_sid}))
        if len(ids)>len(targets):raise Denied("Unexpected child group")
        rows=await asyncio.gather(*(asyncio.wait_for(self.read(ctx,i),8) for i in ids))
        for i,row in zip(ids,rows):_child_identity(ctx,row,i)
        if await asyncio.wait_for(self.load(),5)!=ctx:raise Denied("Admission changed")
        for row in rows:await asyncio.to_thread(observe_child,self.ledger,ctx,row)
        outcome=final_outcome(ctx,targets,rows,accepted,form)
        recorded=await asyncio.to_thread(append_observation,self.ledger,ctx["request"],ctx["parent_sid"],
            ctx["digest"],reason,outcome,ctx["sequence"]+1)
        if recorded is not True:raise Denied("Result already consumed")
        if self.resume is not None:
            return await asyncio.wait_for(self.resume(ctx,outcome),8)
        return hangup()
