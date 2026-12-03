"""Same-site Unix socket control; no public HTTP dispatch endpoint."""
import json
import os
import socket
import stat
from pathlib import Path
MAX=65536

def directory(private,create=False):
    path=Path(private)/"engage-live-control"
    if create:path.mkdir(mode=0o700,exist_ok=True)
    st=path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:
        raise PermissionError("Protected control directory required")
    return path

def exchange(private,message,timeout=40):
    path=directory(private)/"control.sock"
    st=path.lstat()
    if not stat.S_ISSOCK(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:
        raise PermissionError("Protected control socket required")
    raw=json.dumps(message,separators=(",",":")).encode()+b"\n"
    if len(raw)>MAX:raise ValueError("Control message bound")
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        sock.connect(str(path))
        sock.sendall(raw)
        with sock.makefile("rb") as reader:
            data=reader.readline(MAX+1)
    if len(data)>MAX or not data.endswith(b"\n"):raise ValueError("Control response unconfirmed")
    result=json.loads(data)
    if not isinstance(result,dict):raise ValueError("Invalid control response")
    return result
