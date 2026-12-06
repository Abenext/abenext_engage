"""Private, crash-persistent reservation primitive. No provider I/O or live activation.

One active attempt per site. UTC daily count includes every reservation, even failures.
An uncertain attempt is never automatically retried or released. Callers must authenticate
and authorize a route, obtain consent, and verify entitlement before using this primitive.
"""
import datetime as dt
import hmac
import hashlib
import secrets
import time
import os
import re
import sqlite3
import stat
from contextlib import contextmanager
from pathlib import Path

from abenext_engage.live_phone_policy import validate,permits

REQUEST=re.compile(r"(?:in:CA[0-9a-fA-F]{32}|out:[0-9a-f]{32})")
DIGEST=re.compile(r"[0-9a-f]{64}")
CALL_SID=re.compile(r"CA[0-9a-fA-F]{32}")
TERMINAL={"completed","busy","failed","no-answer","canceled"}

class Denied(ValueError):
    pass

def _day(now):
    if not isinstance(now,dt.datetime) or now.tzinfo is None:
        raise Denied("Timezone-aware UTC clock required")
    return now.astimezone(dt.timezone.utc).date().isoformat()

def _protected(path):
    if path.is_symlink():
        raise Denied("Unsafe ledger path")
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        s=os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
            raise Denied("Unsafe ledger permissions")
    finally:
        os.close(fd)

class Ledger:
    def __init__(self,private):
        self.private=Path(private)
        if self.private.is_symlink() or not self.private.is_dir():
            raise Denied("Site-private directory required")
        self.path=self.private/"engage-live-ledger.sqlite3"

    @contextmanager
    def transaction(self):
        _protected(self.path)
        db=sqlite3.connect(str(self.path),timeout=5,isolation_level=None)
        db.row_factory=sqlite3.Row
        try:
            db.execute("PRAGMA journal_mode=DELETE")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS attempts(
                request TEXT PRIMARY KEY, digest TEXT NOT NULL, day TEXT NOT NULL,
                direction TEXT NOT NULL, state TEXT NOT NULL, sid TEXT UNIQUE,
                terminal TEXT, created TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS attempts_day ON attempts(day)")
            db.execute("CREATE TABLE IF NOT EXISTS carrier_dispatch (request TEXT PRIMARY KEY REFERENCES attempts(request))")
            db.execute("CREATE TABLE IF NOT EXISTS live_route_archive (digest TEXT PRIMARY KEY, payload BLOB NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS live_end_requests (request TEXT PRIMARY KEY REFERENCES attempts(request))")
            db.execute("CREATE TABLE IF NOT EXISTS live_carrier_observation (request TEXT PRIMARY KEY REFERENCES attempts(request), status TEXT NOT NULL, duration_seconds INTEGER, observed_at TEXT NOT NULL)")
            db.execute("""CREATE TABLE IF NOT EXISTS media_tickets(
                request TEXT PRIMARY KEY REFERENCES attempts(request),
                token_hash TEXT UNIQUE NOT NULL, expires REAL NOT NULL,
                claimed INTEGER NOT NULL DEFAULT 0)""")
            db.execute("""CREATE TABLE IF NOT EXISTS live_context(
                request TEXT PRIMARY KEY, peer_hash TEXT NOT NULL,
                consent_stage INTEGER NOT NULL DEFAULT 0, expires REAL NOT NULL,
                media_closed INTEGER NOT NULL DEFAULT 0)""")
            db.execute("""CREATE TABLE IF NOT EXISTS live_artifacts(
                request TEXT PRIMARY KEY, expires REAL NOT NULL, transcript TEXT,
                received_wav BLOB, sent_wav BLOB, summary_state TEXT NOT NULL,
                summary TEXT, metrics TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS live_transfer_history(
                request TEXT PRIMARY KEY REFERENCES attempts(request), expires REAL NOT NULL,
                payload BLOB NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS live_parked_media(
                request TEXT PRIMARY KEY REFERENCES attempts(request), expires REAL NOT NULL,
                transcript BLOB, received_wav BLOB, sent_wav BLOB)""")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def reserve(self,request,digest,direction,number,settings,*,now=None):
        now=now or dt.datetime.now(dt.timezone.utc)
        day=_day(now)
        options=validate(settings)
        if not permits(options,direction,number):
            raise Denied("Direction or number not approved")
        if not isinstance(request,str) or not REQUEST.fullmatch(request) or not request.startswith("in:" if direction=="incoming" else "out:"):
            raise Denied("Invalid request identity")
        if not isinstance(digest,str) or not DIGEST.fullmatch(digest):
            raise Denied("Invalid authenticated request fingerprint")
        with self.transaction() as db:
            row=db.execute("SELECT * FROM attempts WHERE request=?",(request,)).fetchone()
            if row:
                peer=db.execute("SELECT peer_hash FROM live_context WHERE request=?",(request,)).fetchone()
                if (not hmac.compare_digest(row["digest"],digest) or row["direction"]!=direction or not peer
                        or not hmac.compare_digest(peer["peer_hash"],hashlib.sha256((digest+number).encode()).hexdigest())):
                    raise Denied("Request identity reused with different payload")
                return {"new":False,"state":row["state"]}
            if db.execute("SELECT 1 FROM attempts a LEFT JOIN media_tickets t ON t.request=a.request LEFT JOIN live_context c ON c.request=a.request WHERE a.state IN ('reserved','submitted','uncertain') OR (t.claimed=1 AND COALESCE(c.media_closed,0)=0) LIMIT 1").fetchone():
                raise Denied("Prior call active or uncertain; reconcile before proceeding")
            used=db.execute("SELECT COUNT(*) FROM attempts WHERE day=?",(day,)).fetchone()[0]
            if used>=options["daily_calls"]:
                raise Denied("UTC daily call limit reached")
            sid=request[3:] if direction=="incoming" else None
            db.execute("INSERT INTO attempts(request,digest,day,direction,state,sid,created) VALUES(?,?,?,?,?,?,?)",
                       (request,digest,day,direction,"reserved",sid,now.isoformat()))
            db.execute("INSERT INTO live_context(request,peer_hash,expires) VALUES(?,?,?)",(request,hashlib.sha256((digest+number).encode()).hexdigest(),now.timestamp()+180))
            return {"new":True,"state":"reserved"}

    def archive_route(self,route):
        import json
        from abenext_engage.live_artifact_crypto import seal,unseal
        fields=("authorized","digest","account_sid","auth_token","calling_number","settings","public_origin")
        original={k:route[k] for k in fields}
        digest=original["digest"]
        if not DIGEST.fullmatch(digest) or original["authorized"] is not True:raise Denied("Authorized route required")
        raw=json.dumps(original,sort_keys=True,separators=(",",":")).encode()
        with self.transaction() as db:
            row=db.execute("SELECT payload FROM live_route_archive WHERE digest=?",(digest,)).fetchone()
            if row:
                if unseal(self.private,digest,"carrier_route",row[0])!=raw:raise Denied("Original route changed")
            else:
                db.execute("INSERT INTO live_route_archive VALUES(?,?)",(digest,seal(self.private,digest,"carrier_route",raw)))
            # Keep original credentials only while an attempt needs reconciliation.
            db.execute("DELETE FROM live_route_archive WHERE digest!=? AND digest NOT IN (SELECT digest FROM attempts WHERE state IN ('reserved','submitted','uncertain'))",(digest,))

    def original_route(self,digest):
        import json
        from abenext_engage.live_artifact_crypto import unseal
        if not isinstance(digest,str) or not DIGEST.fullmatch(digest):raise Denied("Invalid route digest")
        with self.transaction() as db:
            row=db.execute("SELECT payload FROM live_route_archive WHERE digest=?",(digest,)).fetchone()
            if not row:raise Denied("Original route unavailable")
            return json.loads(unseal(self.private,digest,"carrier_route",row[0]))

    def active_calls(self):
        with self.transaction() as db:
            return [dict(row) for row in db.execute("""SELECT a.request,a.digest,a.direction,a.state,a.sid,a.created,
                e.request IS NOT NULL AS end_requested, o.status AS carrier_status,o.observed_at AS carrier_observed_at
                FROM attempts a LEFT JOIN live_end_requests e ON e.request=a.request LEFT JOIN live_carrier_observation o ON o.request=a.request
                WHERE a.state IN ('reserved','submitted','uncertain') ORDER BY a.created LIMIT 2""").fetchall()]

    def request_end(self,request):
        with self.transaction() as db:
            row=db.execute("SELECT state,sid FROM attempts WHERE request=?",(request,)).fetchone()
            if not row or not CALL_SID.fullmatch(row["sid"] or "") or row["state"] not in ("submitted","uncertain","terminal"):
                raise Denied("Known bound call required")
            db.execute("INSERT OR IGNORE INTO live_end_requests VALUES(?)",(request,))
            return True

    def end_requested(self,request):
        with self.transaction() as db:
            return db.execute("SELECT 1 FROM live_end_requests WHERE request=?",(request,)).fetchone() is not None

    def claim_dispatch(self,request,digest,number):
        """Exactly one provider submission claim, including timeout or crash."""
        if not isinstance(request,str) or not request.startswith("out:") or not REQUEST.fullmatch(request) or not DIGEST.fullmatch(digest):
            raise Denied("Invalid dispatch identity")
        with self.transaction() as db:
            row=db.execute("SELECT a.state,a.sid,a.digest,a.direction,c.peer_hash FROM attempts a JOIN live_context c ON a.request=c.request WHERE a.request=?",(request,)).fetchone()
            if (not row or row["state"]!="reserved" or row["sid"] is not None or row["direction"]!="outgoing"
                    or not hmac.compare_digest(row["digest"],digest) or not hmac.compare_digest(row["peer_hash"],hashlib.sha256((digest+number).encode()).hexdigest())):
                raise Denied("Exact reserved outgoing call required")
            try:db.execute("INSERT INTO carrier_dispatch VALUES(?)",(request,))
            except sqlite3.IntegrityError:raise Denied("Provider write already claimed; no retry") from None
        return True

    def bound_attempt(self,request):
        if not isinstance(request,str) or not REQUEST.fullmatch(request):raise Denied("Invalid request")
        with self.transaction() as db:
            row=db.execute("SELECT request,digest,direction,sid,state FROM attempts WHERE request=?",(request,)).fetchone()
            if not row or not CALL_SID.fullmatch(row["sid"] or "") or row["state"] not in ("submitted","uncertain","terminal"):
                raise Denied("No bound carrier identity")
            return dict(row)

    def bind(self,request,sid):
        if not isinstance(sid,str) or not CALL_SID.fullmatch(sid):
            raise Denied("Invalid carrier identity")
        with self.transaction() as db:
            row=db.execute("SELECT state,sid FROM attempts WHERE request=?",(request,)).fetchone()
            if not row or row["state"] not in ("reserved","submitted") or (row["sid"] and row["sid"]!=sid):
                raise Denied("Cannot bind carrier identity")
            if row["state"]=="submitted":
                return False
            db.execute("UPDATE attempts SET state='submitted',sid=? WHERE request=?",(sid,request))
            return True

    def uncertain(self,request):
        with self.transaction() as db:
            changed=db.execute("UPDATE attempts SET state='uncertain' WHERE request=? AND state IN ('reserved','submitted')",(request,)).rowcount
            return changed==1

    def observe_carrier(self,request,sid,status,duration=None):
        """Persist only matched authenticated carrier metadata, not caller identity."""
        if status not in TERMINAL|{"queued","initiated","ringing","in-progress"} or not isinstance(sid,str) or not CALL_SID.fullmatch(sid):
            raise Denied("Known carrier observation required")
        if duration is not None and (type(duration) is not int or not 0<=duration<=86400 or status not in TERMINAL):
            raise Denied("Invalid carrier duration")
        observed=dt.datetime.now(dt.timezone.utc).isoformat()
        with self.transaction() as db:
            row=db.execute("SELECT sid,state,terminal FROM attempts WHERE request=?",(request,)).fetchone()
            if not row or row["sid"]!=sid or row["state"] not in ("submitted","uncertain","terminal"):
                raise Denied("Unmatched carrier observation")
            if row["state"]=="terminal" and row["terminal"]!=status:
                return False
            prior=db.execute("SELECT status,duration_seconds FROM live_carrier_observation WHERE request=?",(request,)).fetchone()
            if prior and prior["status"] in TERMINAL and prior["status"]!=status:
                return False
            if prior and prior["duration_seconds"] is not None:
                duration=prior["duration_seconds"]
            db.execute("INSERT OR REPLACE INTO live_carrier_observation VALUES(?,?,?,?)",(request,status,duration,observed))
        return True

    def finish(self,request,sid,status):
        """Only after independently authenticated terminal carrier evidence.
        An unknown outbound SID cannot be resolved here; operator reconciliation is required.
        """
        if status not in TERMINAL or not isinstance(sid,str) or not CALL_SID.fullmatch(sid):
            raise Denied("Terminal carrier identity required")
        with self.transaction() as db:
            row=db.execute("SELECT state,sid,terminal FROM attempts WHERE request=?",(request,)).fetchone()
            if not row or row["sid"]!=sid:
                raise Denied("Carrier identity mismatch")
            if row["state"]=="terminal":
                if row["terminal"]!=status:
                    raise Denied("Conflicting terminal evidence")
                return False
            if row["state"] not in ("submitted","uncertain"):
                raise Denied("Carrier submission not confirmed")
            db.execute("UPDATE attempts SET state='terminal',terminal=? WHERE request=?",(status,request))
            return True

    def issue_media(self,request,sid,digest,*,required_stage=1,now=None):
        """Require persisted consent before issuing a one-use media ticket."""
        now=time.time() if now is None else now
        if not isinstance(digest,str) or not DIGEST.fullmatch(digest):
            raise Denied("Invalid route digest")
        if type(required_stage) is not int or required_stage not in (1,2):
            raise Denied("Invalid required consent stage")
        token=secrets.token_hex(32)
        with self.transaction() as db:
            if db.execute("SELECT 1 FROM live_end_requests WHERE request=?",(request,)).fetchone():
                raise Denied("Call termination requested")
            row=db.execute("""SELECT a.state,a.sid,a.digest,c.consent_stage,c.expires,c.media_closed
                FROM attempts a JOIN live_context c ON a.request=c.request WHERE a.request=?""",(request,)).fetchone()
            if (not row or row["state"]!="submitted" or row["sid"]!=sid or not hmac.compare_digest(row["digest"],digest)
                    or row["consent_stage"]!=required_stage or row["media_closed"] or not now<row["expires"]):
                raise Denied("Media reservation mismatch")
            if db.execute("SELECT 1 FROM media_tickets WHERE request=?",(request,)).fetchone():
                raise Denied("Media ticket already issued")
            db.execute("INSERT INTO media_tickets(request,token_hash,expires) VALUES(?,?,?)",
                       (request,hashlib.sha256(token.encode("ascii")).hexdigest(),min(now+60,row["expires"])))
        return token

    def claim_media(self,token,sid,digest,*,now=None):
        now=time.time() if now is None else now
        if not isinstance(token,str) or not DIGEST.fullmatch(token) or not isinstance(digest,str) or not DIGEST.fullmatch(digest):
            raise Denied("Invalid media identity")
        hashed=hashlib.sha256(token.encode("ascii")).hexdigest()
        with self.transaction() as db:
            row=db.execute("""SELECT t.request,t.expires,t.claimed,a.sid,a.digest,a.state
                FROM media_tickets t JOIN attempts a ON a.request=t.request WHERE t.token_hash=?""",(hashed,)).fetchone()
            if (not row or row["claimed"] or not now<row["expires"] or row["state"]!="submitted"
                    or row["sid"]!=sid or not hmac.compare_digest(row["digest"],digest)):
                raise Denied("Expired, used or mismatched media ticket")
            if db.execute("SELECT 1 FROM live_end_requests WHERE request=?",(row["request"],)).fetchone():
                raise Denied("Call termination requested")
            db.execute("UPDATE media_tickets SET claimed=1 WHERE request=?",(row["request"],))
            return row["request"]

    def matched_call(self,sid,digest,number,direction):
        with self.transaction() as db:
            row=db.execute("""SELECT a.*,c.peer_hash,c.consent_stage,c.expires,c.media_closed
                FROM attempts a JOIN live_context c ON c.request=a.request WHERE a.sid=?""",(sid,)).fetchone()
            if (not row or row["digest"]!=digest or row["direction"]!=direction
                    or not hmac.compare_digest(row["peer_hash"],hashlib.sha256((digest+number).encode()).hexdigest())):
                raise Denied("Carrier callback identity mismatch")
            return dict(row)

    def decline_consent(self,request,sid,digest,stage,*,now=None):
        """Persist a refusal for the current prompt; no late acceptance or ticket.

        Carrier terminal evidence is still required to release the reservation.
        An out-of-order or repeated callback cannot change an accepted stage.
        """
        now=time.time() if now is None else now
        if type(stage) is not int or stage not in (1,2):
            raise Denied("Invalid consent stage")
        with self.transaction() as db:
            row=db.execute("""SELECT a.state,a.sid,a.digest,c.consent_stage,c.expires
                FROM attempts a JOIN live_context c ON a.request=c.request WHERE a.request=?""",(request,)).fetchone()
            if (not row or row["state"]!="submitted" or row["sid"]!=sid or row["digest"]!=digest
                    or not now<row["expires"]):
                raise Denied("Expired or mismatched consent")
            if row["consent_stage"]==-stage:
                return False
            if row["consent_stage"]!=stage-1:
                raise Denied("Unexpected consent stage")
            db.execute("UPDATE live_context SET consent_stage=? WHERE request=?",(-stage,request))
            return True

    def advance_consent(self,request,sid,digest,stage,*,now=None):
        now=time.time() if now is None else now
        if stage not in (1,2):
            raise Denied("Invalid consent stage")
        with self.transaction() as db:
            if db.execute("SELECT 1 FROM live_end_requests WHERE request=?",(request,)).fetchone():
                raise Denied("Call termination requested")
            row=db.execute("""SELECT a.state,a.sid,a.digest,c.consent_stage,c.expires
                FROM attempts a JOIN live_context c ON c.request=a.request WHERE a.request=?""",(request,)).fetchone()
            if (not row or row["state"]!="submitted" or row["sid"]!=sid or row["digest"]!=digest
                    or row["consent_stage"]!=stage-1 or not now<row["expires"]):
                raise Denied("Expired or duplicate consent")
            db.execute("UPDATE live_context SET consent_stage=? WHERE request=?",(stage,request))

    def park_media(self,request,expires,transcript,received_wav,sent_wav):
        """Persist the consented first AI segment, never the human leg."""
        import json
        from abenext_engage.live_artifact_crypto import seal
        content=json.dumps(transcript,ensure_ascii=False).encode() if transcript is not None else None
        if (content is not None and len(content)>60000) or any(x is not None and len(x)>2_000_000 for x in (received_wav,sent_wav)):
            raise Denied("Artifact size limit")
        with self.transaction() as db:
            row=db.execute("""SELECT a.state,c.media_closed,c.consent_stage,t.claimed
                FROM attempts a JOIN live_context c ON c.request=a.request
                JOIN media_tickets t ON t.request=a.request
                LEFT JOIN live_end_requests e ON e.request=a.request
                WHERE a.request=? AND e.request IS NULL""",(request,)).fetchone()
            if not row or row["state"]!="submitted" or row["media_closed"] or row["consent_stage"]!=2 or row["claimed"]!=1:
                raise Denied("Consented active media required")
            if db.execute("SELECT 1 FROM live_parked_media WHERE request=?",(request,)).fetchone():
                raise Denied("Media already parked")
            db.execute("INSERT INTO live_parked_media VALUES(?,?,?,?,?)",(request,expires,
                seal(self.private,request,"parked_transcript",content),
                seal(self.private,request,"parked_received_audio",received_wav),
                seal(self.private,request,"parked_sent_audio",sent_wav)))

    def close_media(self,request,expires,transcript,received_wav,sent_wav,summary_requested,metrics,*,_terminal_recovery=False):
        import json
        from abenext_engage.live_artifact_crypto import seal,unseal
        from abenext_engage.live_artifact_worker import merge_wavs
        with self.transaction() as db:
            row=db.execute("""SELECT c.media_closed,c.consent_stage,t.claimed,c.expires,
                a.state,a.terminal FROM live_context c JOIN media_tickets t ON c.request=t.request
                JOIN attempts a ON a.request=c.request WHERE c.request=?""",(request,)).fetchone()
            if not row or row["media_closed"]:
                raise Denied("Media completion not authorized")
            if _terminal_recovery:
                # Never override an active media owner or infer carrier
                # termination from a timeout. Leave a generous grace period
                # after the original consent lifetime for the normal finalizer.
                if (row["state"]!="terminal" or row["terminal"] not in TERMINAL
                        or row["expires"]+120>time.time() or row["consent_stage"] not in (1,2)
                        or not (row["claimed"] or db.execute(
                            "SELECT 1 FROM live_parked_media WHERE request=?",(request,)).fetchone())):
                    raise Denied("Terminal media recovery not authorized")
                if any(x is not None for x in (transcript,received_wav,sent_wav)) or summary_requested:
                    raise Denied("Recovery may only preserve existing parked artifacts")
            elif not row["claimed"]:
                raise Denied("Media completion not authorized")
            old=db.execute("SELECT * FROM live_parked_media WHERE request=?",(request,)).fetchone()
            if (old or transcript is not None or received_wav is not None or sent_wav is not None or summary_requested) and row["consent_stage"]!=2:
                raise Denied("Artifact consent absent")
            if old:
                if old["expires"]<=time.time():raise Denied("Parked media expired")
                expires=min(expires,old["expires"])
                raw=unseal(self.private,request,"parked_transcript",old["transcript"])
                if raw is not None:
                    transcript=(json.loads(raw)+(transcript or []))[:100]
                received_wav=merge_wavs(unseal(self.private,request,"parked_received_audio",old["received_wav"]),received_wav)
                sent_wav=merge_wavs(unseal(self.private,request,"parked_sent_audio",old["sent_wav"]),sent_wav)
                metrics={**metrics,"ai_segments_only":True,"human_leg_recorded":False,"parked_segment_preserved":True}
            content=json.dumps(transcript,ensure_ascii=False).encode() if transcript is not None else None
            if (content is not None and len(content)>60000) or any(x is not None and len(x)>2_000_000 for x in (received_wav,sent_wav)):
                raise Denied("Artifact size limit")
            db.execute("INSERT INTO live_artifacts VALUES(?,?,?,?,?,?,?,?)",
                       (request,expires,seal(self.private,request,"transcript",content),
                        seal(self.private,request,"received_audio",received_wav),
                        seal(self.private,request,"sent_audio",sent_wav),
                        "pending" if summary_requested and transcript else "not_requested",None,json.dumps(metrics)))
            db.execute("DELETE FROM live_parked_media WHERE request=?",(request,))
            db.execute("UPDATE live_context SET media_closed=1 WHERE request=?",(request,))
            db.execute("UPDATE attempts SET state='uncertain' WHERE request=? AND state='submitted'",(request,))

    def recover_terminal_media(self):
        """Recover an orphaned media reservation, without a carrier request.

        Only trusted existing terminal observations and the original expired
        call lifetime qualify. A 120-second grace exceeds the bounded relay.
        Never mark transfer success, synthesize audio or reroute a call.
        """
        now=time.time()
        with self.transaction() as db:
            rows=db.execute("""SELECT a.request,a.digest,c.expires,p.expires AS parked_expiry
                FROM attempts a JOIN live_context c ON a.request=c.request
                JOIN media_tickets t ON a.request=t.request
                LEFT JOIN live_parked_media p ON p.request=a.request
                WHERE a.state='terminal' AND c.media_closed=0 AND c.expires<=?
                AND c.consent_stage IN (1,2) AND (t.claimed=1 OR p.request IS NOT NULL)
                ORDER BY c.expires LIMIT 20""",(now-120,)).fetchall()
            pending=[dict(r) for r in rows]
        count=0
        for row in pending:
            try:
                route=self.original_route(row["digest"])
                days=validate(route["settings"])["retention_days"]
                expiry=row["expires"]-180+days*86400
                # Old parked expiry can only shorten retention. Expired
                # artifacts must not be resurrected by recovery.
                if row["parked_expiry"] is not None:
                    expiry=min(expiry,row["parked_expiry"])
                if expiry<=now:
                    with self.transaction() as db:
                        current=db.execute("""SELECT a.state,c.expires,c.media_closed
                            FROM attempts a JOIN live_context c ON a.request=c.request
                            WHERE a.request=?""",(row["request"],)).fetchone()
                        if not current or current["state"]!="terminal" or current["expires"]+120>time.time() or current["media_closed"]:
                            continue
                        db.execute("DELETE FROM live_parked_media WHERE request=?",(row["request"],))
                        db.execute("UPDATE live_context SET media_closed=1 WHERE request=?",(row["request"],))
                else:
                    self.close_media(row["request"],expiry,None,None,None,False,
                        {"relay_completed":False,"recovered_terminal_media":True,
                         "recording_may_be_incomplete":True},_terminal_recovery=True)
                count+=1
            except (Denied,ValueError,KeyError):
                # Conflicting or unreadable evidence remains quarantined.
                continue
        return count

    def claim_summary(self,digest,*,now=None):
        import json
        now=time.time() if now is None else now
        with self.transaction() as db:
            row=db.execute("""SELECT a.request,b.transcript,b.expires FROM attempts a JOIN live_artifacts b
                ON a.request=b.request WHERE a.digest=? AND a.state='terminal' AND a.terminal='completed'
                AND b.summary_state='pending' AND b.expires>? ORDER BY a.created LIMIT 1""",(digest,now)).fetchone()
            if not row:
                return None
            db.execute("UPDATE live_artifacts SET summary_state='reserved' WHERE request=?",(row["request"],))
            from abenext_engage.live_artifact_crypto import unseal
            transcript=json.loads(unseal(self.private,row["request"],"transcript",row["transcript"]))
            return row["request"],transcript,row["expires"]

    def save_summary(self,request,summary,*,now=None):
        now=time.time() if now is None else now
        if summary is not None and (not isinstance(summary,str) or not summary.strip() or len(summary)>1000):
            raise Denied("Invalid summary")
        from abenext_engage.live_artifact_crypto import seal
        encrypted=seal(self.private,request,"summary",summary.encode() if summary else None)
        with self.transaction() as db:
            return db.execute("""UPDATE live_artifacts SET summary_state=?,summary=?
                WHERE request=? AND summary_state='reserved' AND expires>?""",
                ("draft" if summary else "unconfirmed",encrypted,request,now)).rowcount==1

    def purge_expired(self,*,now=None):
        now=time.time() if now is None else now
        with self.transaction() as db:
            # Screen claims retain their tombstone until the parent history
            # expires; remove encrypted targets and SIDs at their own expiry.
            db.execute("""CREATE TABLE IF NOT EXISTS live_transfer_screen(
                request TEXT NOT NULL, sequence INTEGER NOT NULL, expires REAL NOT NULL,
                payload BLOB NOT NULL, PRIMARY KEY(request,sequence))""")
            db.execute("UPDATE live_transfer_screen SET payload=? WHERE expires<=?",(b"",now))
            db.execute("DELETE FROM live_transfer_history WHERE expires<=?",(now,))
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='live_resume_claim'").fetchone():
                db.execute("DELETE FROM live_resume_claim WHERE expires<=? AND request IN (SELECT request FROM attempts WHERE state='terminal')",(now,))
            db.execute("""DELETE FROM live_transfer_screen WHERE expires<=?
                AND request NOT IN (SELECT request FROM live_transfer_history)""",(now,))
            db.execute("DELETE FROM live_parked_media WHERE expires<=?",(now,))
            return db.execute("DELETE FROM live_artifacts WHERE expires<=?",(now,)).rowcount

    def history(self,*,now=None):
        now=time.time() if now is None else now
        with self.transaction() as db:
            rows=db.execute("""SELECT a.request,a.direction,a.state,a.terminal,a.created,
                b.expires,b.summary_state,b.metrics,COALESCE(a.terminal,o.status) AS carrier_status,
                o.duration_seconds,o.observed_at AS carrier_observed_at,
                b.transcript IS NOT NULL AS transcript_available,
                b.received_wav IS NOT NULL AS received_audio,b.sent_wav IS NOT NULL AS sent_audio
                FROM attempts a LEFT JOIN live_artifacts b ON a.request=b.request AND b.expires>?
                LEFT JOIN live_carrier_observation o ON o.request=a.request
                ORDER BY a.created DESC LIMIT 100""",(now,)).fetchall()
            from abenext_engage.transfer_history import history_metadata
            result=[]
            for row in rows:
                item=dict(row)
                item.update(history_metadata(self.private,db,item["request"],now))
                result.append(item)
            return result

    def artifact(self,request,kind,*,now=None):
        now=time.time() if now is None else now
        fields={"transcript":"transcript","received_audio":"received_wav","sent_audio":"sent_wav","summary":"summary"}
        if not isinstance(request,str) or not REQUEST.fullmatch(request) or kind not in fields:
            raise Denied("Invalid artifact request")
        with self.transaction() as db:
            row=db.execute("SELECT "+fields[kind]+" FROM live_artifacts WHERE request=? AND expires>?",(request,now)).fetchone()
            if not row or row[0] is None:
                raise Denied("Artifact unavailable or expired")
            from abenext_engage.live_artifact_crypto import unseal
            data=unseal(self.private,request,kind,row[0])
            return data if kind.endswith("_audio") else data.decode("utf-8")
