"""Authenticated per-site artifact encryption; no plaintext fallback or implicit rekey."""
import os
import stat
from pathlib import Path

KEY_FILE="engage-live-artifact.key"
PREFIX=b"ABX1"

def key_path(private):
    root=Path(private)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Protected site directory required")
    return root/KEY_FILE

def load_key(private):
    fd=os.open(key_path(private),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        st=os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077 or st.st_size!=32:
            raise ValueError("Invalid private artifact key")
        key=stream.read(33)
        if len(key)!=32:
            raise ValueError("Invalid key")
        return key

def initialize(private):
    """Explicit maintenance only. Never silently replace a missing key for an existing ledger."""
    path=key_path(private)
    try:
        load_key(private)
        return "preserved"
    except FileNotFoundError:
        pass
    if os.path.lexists(Path(private)/"engage-live-ledger.sqlite3"):
        raise ValueError("Existing ledger requires original key or reviewed recovery")
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:
        stream.write(os.urandom(32));stream.flush();os.fsync(stream.fileno())
    directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(directory)
    finally: os.close(directory)
    load_key(private)
    return "initialized"

def aad(request,field):
    return ("abenext-live:v1:"+request+":"+field).encode("ascii")

def seal(private,request,field,value):
    if value is None:return None
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if not isinstance(value,bytes):raise ValueError("Bytes required")
    nonce=os.urandom(12)
    return PREFIX+nonce+AESGCM(load_key(private)).encrypt(nonce,value,aad(request,field))

def unseal(private,request,field,value):
    if value is None:return None
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if not isinstance(value,bytes) or not value.startswith(PREFIX) or len(value)<32:
        raise ValueError("Legacy or invalid artifact; no plaintext fallback")
    return AESGCM(load_key(private)).decrypt(value[4:16],value[16:],aad(request,field))
