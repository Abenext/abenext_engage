"""Small fail-closed operator preview budget; never a commercial usage meter."""
import datetime as dt
import fcntl
import json
import os
import re
import stat
from contextlib import contextmanager,ExitStack
from pathlib import Path

MAX_TOTAL=24
MAX_DAY=8

@contextmanager
def private_lock(private,filename):
    fd=os.open(Path(private)/filename,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    with os.fdopen(fd,"a") as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
            raise RuntimeError("Unsafe preview lock")
        fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

@contextmanager
def provider_slot(private):
    with ExitStack() as stack:
        for number in range(2):
            try:
                stack.enter_context(private_lock(private,"engage-channel-ai-slot-%d.lock"%number))
            except BlockingIOError:
                continue
            break
        else:
            raise RuntimeError("Both preview slots busy")
        yield

def next_ledger(entries,event,day):
    if not isinstance(entries,list) or len(entries)>MAX_TOTAL or not isinstance(event,str) or not re.fullmatch(r"[a-f0-9]{32}",event):
        raise ValueError("Invalid preview ledger or event")
    today=dt.date.fromisoformat(day)
    known=set()
    for item in entries:
        if not isinstance(item,list) or len(item)!=2 or not isinstance(item[1],str) or not re.fullmatch(r"[a-f0-9]{32}",item[1]) or item[1] in known or dt.date.fromisoformat(item[0])>today:
            raise ValueError("Invalid preview ledger")
        known.add(item[1])
    if event in known:
        raise ValueError("Previously reserved event; do not retry")
    if len(entries)>=MAX_TOTAL or sum(item[0]==day for item in entries)>=MAX_DAY:
        raise ValueError("Preview attempt budget exhausted")
    return [*entries,[day,event]]

def reserve(private,event,read,store,now=None):
    day=(now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc).date().isoformat()
    path=Path(private)/"engage-channel-ai-budget.json"
    with private_lock(private,"engage-channel-ai-budget.lock"):
        try:
            entries=json.loads(read(path))
        except FileNotFoundError:
            entries=[]
        updated=next_ledger(entries,event,day)
        value=json.dumps(updated,separators=(",",":"))
        store(path,value)
        if read(path)!=value:
            raise RuntimeError("Reservation not confirmed")
