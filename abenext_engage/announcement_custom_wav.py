"""Bounded private, revision-bound custom announcement review WAVs.
No runtime manifest approval or live publication.
"""
import base64,hashlib,io,json,os,re,stat,tempfile,wave
from pathlib import Path
from abenext_engage.agent_policy import valid_id
from abenext_engage.announcement_manager_policy import ROLES
from abenext_engage.transfer_media import wav_frames

MAX=330000
def decode(value):
    if not isinstance(value,str) or len(value)>4*((MAX+2)//3):raise ValueError("WAV size limit")
    return base64.b64decode(value,validate=True)

def inspect(raw):
    if not isinstance(raw,bytes) or not 44<=len(raw)<=MAX:raise ValueError("WAV size limit")
    digest=hashlib.sha256(raw).hexdigest()
    wav_frames(raw,digest)
    with wave.open(io.BytesIO(raw),"rb") as w:seconds=w.getnframes()/8000
    return {"sha256":digest,"seconds":seconds,"approved":False,"live_enabled":False}

def identity(agent,revision,role):
    if not valid_id(agent) or not isinstance(revision,str) or not re.fullmatch(r"[a-f0-9]{32}",revision) or role not in ROLES:
        raise ValueError("Exact agent, revision and announcement required")
    return agent+"-"+role+".wav"

def root(private):
    p=Path(private)/"engage-announcement-review"
    try:p.mkdir(mode=0o700)
    except FileExistsError:pass
    return os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)

def check_dir(fd):
    info=os.fstat(fd)
    if info.st_uid!=os.getuid() or info.st_mode&0o077:raise ValueError("Private review directory required")

def read_at(fd,name):
    f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    with os.fdopen(f,"rb") as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077 or info.st_size>MAX+64:
            raise ValueError("Unsafe review asset")
        raw=stream.read(MAX+65)
    if len(raw)>MAX+64:raise ValueError("Review asset size")
    return raw

def store(private,agent,revision,role,raw):
    name=identity(agent,revision,role);meta=inspect(raw)
    fd=root(private)
    tmp=None
    try:
        check_dir(fd)
        try:read_at(fd,name)
        except FileNotFoundError:pass
        # Single atomic envelope: revision and bytes cannot be torn apart.
        import secrets
        tmp=".review-"+secrets.token_hex(16)
        f=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
        with os.fdopen(f,"wb") as stream:
            stream.write(revision.encode("ascii")+b"\n"+raw);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,name,src_dir_fd=fd,dst_dir_fd=fd)
        tmp=None
        if read_at(fd,name)!=revision.encode("ascii")+b"\n"+raw:raise ValueError("Read-back failed")
        return meta
    finally:
        if tmp is not None:
            try:os.unlink(tmp,dir_fd=fd)
            except FileNotFoundError:pass
        os.close(fd)

def load(private,agent,revision,role):
    name=identity(agent,revision,role)
    fd=root(private)
    try:
        check_dir(fd)
        raw=read_at(fd,name)
        if raw[:33]!=revision.encode("ascii")+b"\n":raise ValueError("Stale review asset; upload for current draft")
        wav=raw[33:]
        return inspect(wav),wav
    finally:os.close(fd)

def remove(private,agent,revision,role,expected_sha256):
    name=identity(agent,revision,role)
    fd=root(private)
    try:
        check_dir(fd)
        raw=read_at(fd,name)
        if raw[:33]!=revision.encode("ascii")+b"\n" or inspect(raw[33:])["sha256"]!=expected_sha256:
            raise ValueError("Exact current review required")
        os.unlink(name,dir_fd=fd)
    finally:os.close(fd)
