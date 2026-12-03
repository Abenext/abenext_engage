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

from abenext_engage.live_phone_policy import validate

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
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS attempts(
                request TEXT PRIMARY KEY, digest TEXT NOT NULL, day TEXT NOT NULL,
                direction TEXT NOT NULL, state TEXT NOT NULL, sid TEXT UNIQUE,
                terminal TEXT, created TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS attempts_day ON attempts(day)")
            db.execute("""CREATE TABLE IF NOT EXISTS media_tickets(
                request TEXT PRIMARY KEY REFERENCES attempts(request),
                token_hash TEXT UNIQUE NOT NULL, expires REAL NOT NULL,
                claimed INTEGER NOT NULL DEFAULT 0)""")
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
        if direction not in ("incoming","outgoing") or options[direction] is not True or number not in options["allowed_numbers"]:
            raise Denied("Direction or number not approved")
        if not isinstance(request,str) or not REQUEST.fullmatch(request) or not request.startswith("in:" if direction=="incoming" else "out:"):
            raise Denied("Invalid request identity")
        if not isinstance(digest,str) or not DIGEST.fullmatch(digest):
            raise Denied("Invalid authenticated request fingerprint")
        with self.transaction() as db:
            row=db.execute("SELECT * FROM attempts WHERE request=?",(request,)).fetchone()
            if row:
                if not hmac.compare_digest(row["digest"],digest):
                    raise Denied("Request identity reused with different payload")
                return {"new":False,"state":row["state"]}
            if db.execute("SELECT 1 FROM attempts WHERE state IN ('reserved','submitted','uncertain') LIMIT 1").fetchone():
                raise Denied("Prior call active or uncertain; reconcile before proceeding")
            used=db.execute("SELECT COUNT(*) FROM attempts WHERE day=?",(day,)).fetchone()[0]
            if used>=options["daily_calls"]:
                raise Denied("UTC daily call limit reached")
            sid=request[3:] if direction=="incoming" else None
            db.execute("INSERT INTO attempts(request,digest,day,direction,state,sid,created) VALUES(?,?,?,?,?,?,?)",
                       (request,digest,day,direction,"reserved",sid,now.isoformat()))
            return {"new":True,"state":"reserved"}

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

    def issue_media(self,request,sid,digest,*,now=None):
        """Only a trusted consent handler may request this one-use ticket."""
        now=time.time() if now is None else now
        if not isinstance(digest,str) or not DIGEST.fullmatch(digest):
            raise Denied("Invalid route digest")
        token=secrets.token_hex(32)
        with self.transaction() as db:
            row=db.execute("SELECT state,sid,digest FROM attempts WHERE request=?",(request,)).fetchone()
            if not row or row["state"]!="submitted" or row["sid"]!=sid or not hmac.compare_digest(row["digest"],digest):
                raise Denied("Media reservation mismatch")
            if db.execute("SELECT 1 FROM media_tickets WHERE request=?",(request,)).fetchone():
                raise Denied("Media ticket already issued")
            db.execute("INSERT INTO media_tickets(request,token_hash,expires) VALUES(?,?,?)",
                       (request,hashlib.sha256(token.encode("ascii")).hexdigest(),now+60))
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
            db.execute("UPDATE media_tickets SET claimed=1 WHERE request=?",(row["request"],))
            return row["request"]
