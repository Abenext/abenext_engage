#!/usr/bin/env python3
"""Provision the reviewed soft-piano sample locally; no service activation."""
import argparse
import hashlib
import io
import json
import os
import secrets
import stat
import wave
from pathlib import Path

FILENAME="hold-soft-piano-v1.wav"
SHA256="070e2a36e66d2aff9f966f3dd9e898e3d77fdf2e863e834a87f7526204964c22"

def read_sample(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Regular source WAV required")
        raw=stream.read(330001)
    if len(raw)>330000 or hashlib.sha256(raw).hexdigest()!=SHA256:
        raise ValueError("Use the exact reviewed soft-piano WAV")
    with wave.open(io.BytesIO(raw),"rb") as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype(),w.getnframes())!=(1,2,8000,"NONE",120000):
            raise ValueError("Expected 15-second mono PCM16 8 kHz WAV")
        if len(w.readframes(120000))!=240000:
            raise ValueError("Incomplete WAV")
    return raw

def provision(private,source):
    raw=read_sample(source)
    private=Path(private)
    rootfd=os.open(private,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        if os.fstat(rootfd).st_uid!=os.getuid():
            raise PermissionError("Run as the site-private directory owner")
        try:os.mkdir("engage-transfer-audio",0o700,dir_fd=rootfd)
        except FileExistsError:pass
        directory=os.open("engage-transfer-audio",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=rootfd)
        try:
            info=os.fstat(directory)
            if info.st_uid!=os.getuid() or info.st_mode&0o077:
                raise PermissionError("Protected audio directory required")
            def existing():
                try:fd=os.open(FILENAME,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
                except FileNotFoundError:return False
                with os.fdopen(fd,"rb") as stream:
                    st=os.fstat(stream.fileno())
                    if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:
                        raise PermissionError("Unsafe existing audio")
                    if stream.read(330001)!=raw:
                        raise ValueError("Existing version differs; no overwrite")
                return True
            state="already_present"
            if not existing():
                tmp=".hold-"+secrets.token_hex(16)
                fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=directory)
                try:
                    with os.fdopen(fd,"wb") as stream:
                        stream.write(raw);stream.flush();os.fsync(stream.fileno())
                    try:
                        os.link(tmp,FILENAME,src_dir_fd=directory,dst_dir_fd=directory,follow_symlinks=False)
                        state="installed"
                    except FileExistsError:
                        if not existing():raise
                    os.fsync(directory)
                finally:os.unlink(tmp,dir_fd=directory)
            if not existing():raise ValueError("Audio read-back failed")
            return {"state":state,"hold_manifest_entry":{"filename":FILENAME,"sha256":SHA256},
                    "duration_seconds":15,"bundle_approval_verified":False,"live_enabled":False}
        finally:os.close(directory)
    finally:os.close(rootfd)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private",required=True,type=Path)
    p.add_argument("--source",required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(provision(a.private,a.source),indent=2))
