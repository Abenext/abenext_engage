"""Bounded private synthetic inbox; no real customer messages or network.

Persist only opaque identifiers, configuration/source revisions, language, state
and match category. The payload is always fixed fictional text. SQLite unique
keys and transactions enforce replay safety across processes.
"""
import hashlib
import hmac
import json
import os
import re
import sqlite3
import stat
from contextlib import contextmanager
from pathlib import Path
from abenext_engage.channel_intake import fictional_event,exchange_identity
from abenext_engage.chat_channel_policy import CHANNELS
from abenext_engage.channel_rehearsal import rehearse
from abenext_engage.e4_policy import LANGUAGES,reply

MAX_RECORDS=128
TEXT="Fictional callback test"
FIELDS=("id","channel","route","snapshot","state","match_status")
MATCHES=("FAQ match","Document excerpt","Ambiguous FAQ","No match")

def rehearsal_event(key,channel,account,revision,event_id,source_modified,language):
    if channel not in CHANNELS or language not in LANGUAGES:
        raise ValueError("Invalid route")
    incoming=fictional_event("TEST-INBOX",event_id,TEXT)
    # Separate namespace from Conversation History; no collision with manual exchanges.
    scoped=hmac.new(key,b"synthetic-inbox-v1",hashlib.sha256).digest()
    route,event=exchange_identity(scoped,channel,account,incoming,revision)
    snapshot=hmac.new(scoped,json.dumps([route,source_modified,language],separators=(",",":")).encode(),hashlib.sha256).hexdigest()
    return {"id":event,"channel":channel,"route":route,"snapshot":snapshot,"language":language}

def validate(record):
    if not isinstance(record,dict) or set(record)!={"id","channel","route","snapshot","language"}:
        raise ValueError("Invalid synthetic record")
    if record["channel"] not in CHANNELS or record["language"] not in LANGUAGES:
        raise ValueError("Invalid route")
    for field,pattern in (("id",r"[a-f0-9]{32}"),("route",r"TEST-CH-[a-f0-9]{32}"),("snapshot",r"[a-f0-9]{64}")):
        if not isinstance(record[field],str) or not re.fullmatch(pattern,record[field]):
            raise ValueError("Invalid identity")
    return record

@contextmanager
def database(private):
    path=Path(private)/"engage-synthetic-inbox.sqlite3"
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077 or info.st_size>1024*1024:
            raise RuntimeError("Unsafe inbox file")
        db=sqlite3.connect(str(path),timeout=2,isolation_level=None)
        db.row_factory=sqlite3.Row
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("CREATE TABLE IF NOT EXISTS inbox (id TEXT PRIMARY KEY, channel TEXT NOT NULL, route TEXT NOT NULL, snapshot TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('Queued','Processed')), match_status TEXT NOT NULL)")
            yield db
        finally:
            db.close()
    finally:
        os.close(fd)

def existing(db,record):
    found=db.execute("SELECT id,channel,route,snapshot,state,match_status FROM inbox WHERE id=?",(record["id"],)).fetchone()
    if found is None:
        return None
    result=dict(found)
    if any(result[key]!=record[key] for key in ("channel","route","snapshot")):
        raise ValueError("Replay conflicts with the original route or source revision")
    return result

def enqueue(private,record):
    validate(record)
    with database(private) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            entry=existing(db,record)
            duplicate=entry is not None
            if not duplicate:
                if db.execute("SELECT COUNT(*) FROM inbox").fetchone()[0]>=MAX_RECORDS:
                    raise ValueError("Synthetic inbox lifetime limit reached")
                db.execute("INSERT INTO inbox VALUES (?,?,?,?,?,?)",(record["id"],record["channel"],record["route"],record["snapshot"],"Queued",""))
                entry=existing(db,record)
            db.commit()
            return entry,duplicate
        except Exception:
            db.rollback()
            raise

def process(private,record,source):
    validate(record)
    with database(private) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            entry=existing(db,record)
            if entry is None:
                raise ValueError("Event not queued")
            if entry["state"]=="Queued":
                rehearsal=rehearse(record["channel"],record["language"],source)
                if not rehearsal["passed"]:
                    raise RuntimeError("Synthetic callback validation failed")
                match=reply(TEXT,record["language"],[source])["match_status"]
                if match not in MATCHES:
                    raise ValueError("Unexpected match category")
                db.execute("UPDATE inbox SET state='Processed',match_status=? WHERE id=? AND state='Queued'",(match,record["id"]))
                entry=existing(db,record)
            db.commit()
            return entry
        except Exception:
            db.rollback()
            raise

def status(private):
    with database(private) as db:
        counts={row[0]:row[1] for row in db.execute("SELECT state,COUNT(*) FROM inbox GROUP BY state")}
    return {"queued":counts.get("Queued",0),"processed":counts.get("Processed",0),"total":sum(counts.values()),"limit":MAX_RECORDS}
