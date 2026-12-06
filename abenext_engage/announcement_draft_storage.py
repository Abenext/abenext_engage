"""Bounded private announcement draft storage, separate from credential limits."""
import os
import stat
import tempfile

LIMIT=16384

def read_cipher(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077 or info.st_size>LIMIT:
            raise ValueError("Unsafe announcement draft file")
        raw=stream.read(LIMIT+1)
        if not raw or len(raw)>LIMIT:raise ValueError("Invalid announcement draft length")
        return raw.decode("ascii")

def store_cipher(path,cipher):
    raw=cipher.encode("ascii")
    if not raw or len(raw)>LIMIT:raise ValueError("Invalid announcement draft length")
    try:read_cipher(path)
    except FileNotFoundError:pass
    fd,tmp=tempfile.mkstemp(prefix=".engage-announcement-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
