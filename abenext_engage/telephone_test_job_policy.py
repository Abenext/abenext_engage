"""Single operator-approved GUI test job. No automatic retry."""
import json
import math
import os
import stat
import time
from pathlib import Path

def root(private,create=False):
    p=Path(private)/"engage-telephone-test"
    if create:p.mkdir(mode=0o700,exist_ok=True)
    st=p.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:raise ValueError("Protected test directory required")
    return p

def exclusive(p,value):
    fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"w") as stream:
        json.dump(value,stream,separators=(",",":"));stream.flush();os.fsync(stream.fileno())
    d=os.open(p.parent,os.O_DIRECTORY|os.O_RDONLY)
    try:os.fsync(d)
    finally:os.close(d)

def available(p):
    return not any(os.path.lexists(p/n) for n in ("job.reserved","worker.started","attempt.reserved","stop"))

def verify(arm,agent,plan,fingerprint,*,now=None):
    now=time.time() if now is None else now
    if not isinstance(arm,dict) or set(arm)!={"agent","plan","fingerprint","expires"}:raise PermissionError("Exact local operator approval required")
    expiry=arm["expires"]
    if type(expiry) not in (int,float) or not math.isfinite(expiry) or not now<expiry<=now+900:
        raise PermissionError("Operator authorization expired")
    if arm["agent"]!=agent or arm["plan"]!=plan or arm["fingerprint"]!=fingerprint:
        raise PermissionError("Test plan or saved credentials changed")
    return True
