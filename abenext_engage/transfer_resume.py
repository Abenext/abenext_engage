"""Isolated one-use fresh media ticket transition for non-retaining calls.

Trusted owner must prove old relay and socket have fully quiesced, hold
cleared, verified carrier failure/release and caller still present. No
default production handoff; do not invoke ordinary finalizer on a parked
stream. Artifact-enabled calls are deliberately excluded until segmentation
and finalization are accepted.
"""
import hashlib
import math
import json
import secrets
import time
from urllib.parse import urlsplit
from xml.etree.ElementTree import Element,SubElement,tostring
from abenext_engage.live_call_ledger import REQUEST,CALL_SID,DIGEST,Denied
from abenext_engage.live_artifact_crypto import unseal
from abenext_engage.live_phone_policy import validate
from abenext_engage.live_media_service import origin,MEDIA

def issue_resume(ledger,request,sid,digest,settings,public_origin,*,evidence):
    """Atomically rotate the claimed ticket once after verified failure.

    Evidence is supplied only by independent authenticated runtime ownership
    checks, never by caller text or a browser. Existing parent deadline remains
    unchanged. The old ticket becomes invalid. Caller must enforce remaining
    lifetime on the new relay; this does not create a new call.
    """
    cfg=validate(settings)
    base=origin(public_origin)
    required=("old_relay_closed","old_socket_released","hold_stopped","bridge_released",
              "parent_present","fresh_authorization")
    if (not isinstance(request,str) or not REQUEST.fullmatch(request)
            or not isinstance(sid,str) or not CALL_SID.fullmatch(sid)
            or not isinstance(digest,str) or not DIGEST.fullmatch(digest)
            or not isinstance(evidence,dict) or any(evidence.get(k) is not True for k in required)
            or evidence.get("stopped") is not False or type(evidence.get("remaining_seconds")) is not int
            or not 1<=evidence["remaining_seconds"]<=cfg["max_seconds"]
            or (any(cfg[k] for k in ("recording","transcript","automatic_summary")) and evidence.get("ai_segments_only") is not True)):
        raise Denied("Verified non-retaining fresh media transition required")
    now=time.time()
    token=secrets.token_hex(32)
    with ledger.transaction() as db:
        row=db.execute("""SELECT a.sid,a.digest,a.state,c.consent_stage,c.media_closed,c.expires,
            t.claimed,e.request AS stop_request FROM attempts a JOIN live_context c ON a.request=c.request
            JOIN media_tickets t ON t.request=a.request LEFT JOIN live_end_requests e ON a.request=e.request
            WHERE a.request=?""",(request,)).fetchone()
        if (not row or row["sid"]!=sid or row["digest"]!=digest or row["state"]!="submitted"
                or row["consent_stage"]!=(2 if any(cfg[k] for k in ("recording","transcript","automatic_summary")) else 1) or row["media_closed"] or row["claimed"]!=1
                or row["stop_request"] or row["expires"]<=now):
            raise Denied("Active parent and claimed old ticket required")
        if any(cfg[k] for k in ("recording","transcript","automatic_summary")):
            if not db.execute("SELECT 1 FROM live_parked_media WHERE request=? AND expires>?",(request,now)).fetchone():
                raise Denied("Consented parked AI segment required")
        h=db.execute("SELECT expires,payload FROM live_transfer_history WHERE request=?",(request,)).fetchone()
        if not h or h["expires"]<=now:raise Denied("Transfer history absent")
        data=json.loads(unseal(ledger.private,request,"transfer_history",h["payload"]))
        if data["events"][-1]["event"] not in ("busy","no_answer","failed","unavailable"):
            raise Denied("Verified failed transfer required")
        original=db.execute("SELECT payload FROM live_route_archive WHERE digest=?",(digest,)).fetchone()
        if not original:raise Denied("Original route unavailable")
        route=json.loads(unseal(ledger.private,digest,"carrier_route",original["payload"]))
        if route.get("authorized") is not True or route.get("digest")!=digest or route.get("public_origin")!=base or validate(route["settings"])!=cfg:
            raise Denied("Exact original route required")
        db.execute("""CREATE TABLE IF NOT EXISTS live_resume_claim(
            request TEXT PRIMARY KEY, expires REAL NOT NULL, relay_deadline REAL)""")
        if db.execute("SELECT 1 FROM live_resume_claim WHERE request=?",(request,)).fetchone():
            raise Denied("Fresh media transition already claimed")
        expiry=min(row["expires"],now+evidence["remaining_seconds"],now+60)
        # Upgrade pre-existing review-branch databases in place.
        if "relay_deadline" not in {r[1] for r in db.execute("PRAGMA table_info(live_resume_claim)")}:
            db.execute("ALTER TABLE live_resume_claim ADD COLUMN relay_deadline REAL")
        db.execute("INSERT INTO live_resume_claim(request,expires,relay_deadline) VALUES(?,?,?)",
            (request,h["expires"],expiry))
        db.execute("UPDATE media_tickets SET token_hash=?,expires=?,claimed=0 WHERE request=?",
            (hashlib.sha256(token.encode("ascii")).hexdigest(),expiry,request))
    root=Element("Response")
    stream=SubElement(SubElement(root,"Connect"),"Stream",url="wss://"+urlsplit(base).netloc+MEDIA)
    SubElement(stream,"Parameter",name="ticket",value=token)
    SubElement(root,"Hangup")
    return tostring(root,encoding="unicode")


def resumed_seconds(ledger,request):
    """Remaining original lifetime for a rotated ticket, not a fresh budget."""
    with ledger.transaction() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='live_resume_claim'").fetchone():
            return None
        columns={r[1] for r in db.execute("PRAGMA table_info(live_resume_claim)")}
        if "relay_deadline" not in columns:
            return 0 if db.execute("SELECT 1 FROM live_resume_claim WHERE request=?",(request,)).fetchone() else None
        row=db.execute("SELECT relay_deadline FROM live_resume_claim WHERE request=?",(request,)).fetchone()
        return None if row is None else max(0,math.floor((row[0] or 0)-time.time()))
