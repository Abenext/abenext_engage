"""Internal Twilio handover planning and reconciliation, not a live dialer.

Only a trusted runtime may use a separately approved mapping and immutable
digest. No public handler, route admission, carrier write or resume is wired.
"""
import hashlib
import hmac
import json
import re
from xml.etree.ElementTree import Element, SubElement, tostring
from abenext_engage.transfer_draft_policy import validate
from abenext_engage.live_phone_policy import valid_number
from abenext_engage.live_media_service import origin
from abenext_engage.live_call_ledger import CALL_SID, DIGEST, TERMINAL

SIP=re.compile(r"sip:[A-Za-z0-9_.+\-]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9.\-]{0,251}[A-Za-z0-9])?;transport=tls")

def mapping_digest(settings,mapping):
    """Digest of exact validated draft and explicit operator mapping."""
    cfg=validate(settings)
    if not isinstance(mapping,dict) or len(mapping)>10:
        raise ValueError("Explicit destination mapping required")
    required={r["destination"].casefold() for r in cfg["destinations"] if r["kind"] not in ("mobile","landline")}
    if set(mapping)!=required or any(not isinstance(v,str) or not SIP.fullmatch(v) for v in mapping.values()):
        raise ValueError("Exact TLS SIP mapping required")
    return hashlib.sha256(json.dumps({"settings":cfg,"mapping":mapping},sort_keys=True,separators=(",",":")).encode()).hexdigest()

def dial_plan(settings,mapping,approved_digest,indices,*,public_origin,caller_id,remaining_seconds,leg_limit):
    """Build bounded TwiML for a future authenticated parent bridge.

    A digest is configuration binding, not entitlement or authorization.
    The caller must independently authorize, durably reserve and reconcile
    every child. This module does not publish the action/screening handlers.
    """
    cfg=validate(settings)
    actual=mapping_digest(cfg,mapping)
    if (not isinstance(approved_digest,str) or not DIGEST.fullmatch(approved_digest)
            or not hmac.compare_digest(actual,approved_digest) or not cfg["enabled"]
            or not valid_number(caller_id) or type(leg_limit) is not int or not 1<=leg_limit<=10
            or not isinstance(indices,tuple) or not 1<=len(indices)<=leg_limit
            or any(type(i) is not int or not 0<=i<len(cfg["destinations"]) for i in indices)
            or len(set(indices))!=len(indices) or type(remaining_seconds) is not int
            or not cfg["ring_timeout"]+6<=remaining_seconds<=90):
        raise ValueError("Approved bounded transfer plan required")
    if cfg["strategy"]!="simultaneous" and len(indices)!=1:
        raise ValueError("Single leg required")
    if cfg["strategy"]=="simultaneous" and indices!=tuple(range(len(cfg["destinations"]))):
        raise ValueError("Exact simultaneous group required")
    base=origin(public_origin)
    targets=[]
    root=Element("Response")
    dial=SubElement(root,"Dial",callerId=caller_id,timeout=str(cfg["ring_timeout"]),
        timeLimit=str(remaining_seconds-cfg["ring_timeout"]-5),
        action=base+"/engage-live/transfer-result",method="POST",record="do-not-record",answerOnBridge="true")
    for i in indices:
        row=cfg["destinations"][i]
        number=row["kind"] in ("mobile","landline")
        target=row["destination"] if number else mapping[row["destination"].casefold()]
        if target==caller_id or target in targets:
            raise ValueError("Duplicate or self-routing destination")
        targets.append(target)
        SubElement(dial,"Number" if number else "Sip",url=base+"/engage-live/transfer-screen",
            method="POST",statusCallback=base+"/engage-live/transfer-child",
            statusCallbackMethod="POST",statusCallbackEvent="initiated ringing answered completed").text=target
    return {"twiml":tostring(root,encoding="unicode"),"targets":tuple(targets)}

def reconcile_group(parent_sid,account_sid,targets,rows,*,accepted_sid=None,bridge_sid=None):
    """Reconcile independently authenticated carrier rows, never raw webhooks.

    Child SID, parent, account and mapped destination must match. Missing
    legs, connected voicemail, or unconfirmed bridge are uncertain. Only
    a trusted screening handler can supply an affirmative accepted SID.
    """
    if (not isinstance(parent_sid,str) or not CALL_SID.fullmatch(parent_sid)
            or not isinstance(account_sid,str) or not re.fullmatch(r"AC[0-9a-fA-F]{32}",account_sid)
            or not isinstance(targets,tuple) or not 1<=len(targets)<=10
            or not all(isinstance(t,str) and (valid_number(t) or SIP.fullmatch(t)) for t in targets)
            or len(set(targets))!=len(targets) or not isinstance(rows,list)
            or len(rows)!=len(targets)):
        return "uncertain"
    by_target={}
    seen=set()
    for row in rows:
        if not isinstance(row,dict):return "uncertain"
        sid=row.get("sid")
        target=row.get("to")
        if (not isinstance(sid,str) or not CALL_SID.fullmatch(sid) or sid==parent_sid or sid in seen
                or row.get("parent_call_sid")!=parent_sid or row.get("account_sid")!=account_sid
                or row.get("direction")!="outbound-dial" or not isinstance(target,str)
                or target not in targets or target in by_target):
            return "uncertain"
        seen.add(sid)
        by_target[target]=row
    if accepted_sid is not None or bridge_sid is not None:
        if not isinstance(accepted_sid,str) or accepted_sid!=bridge_sid:return "uncertain"
        winner=next((r for r in rows if r["sid"]==accepted_sid),None)
        if (winner and winner.get("status")=="in-progress" and
                all(r is winner or r.get("status") in TERMINAL for r in rows)):
            return "human_confirmed"
        return "uncertain"
    states=[r.get("status") for r in rows]
    if any(s not in ("busy","no-answer","failed","canceled") for s in states):
        return "uncertain"
    return "busy" if all(s=="busy" for s in states) else "no_answer" if "no-answer" in states else "failed"

def resume_permitted(*,group_outcome,bridge_released,hold_stopped,parent_present,fresh_authorization,remaining_seconds,stopped):
    """Policy gate for a new AI session; never reuses an old media ticket."""
    return (group_outcome in ("busy","no_answer","failed") and bridge_released is True
        and hold_stopped is True and parent_present is True and fresh_authorization is True
        and stopped is False and type(remaining_seconds) is int and 1<=remaining_seconds<=90)
