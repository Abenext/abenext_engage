#!/usr/bin/env python3
"""Read-only local UAT preflight. Never loads secrets, calls providers or enables services."""
import argparse
import json
import hashlib
import wave
import io
import os
import re
import stat
import subprocess
from pathlib import Path

def protected(path,kind):
    try:s=path.lstat()
    except FileNotFoundError:return False
    return kind(s.st_mode) and s.st_uid==os.getuid() and not s.st_mode&0o077

def git(app,*args):
    try:
        p=subprocess.run(["git","-C",str(app),*args],capture_output=True,text=True,timeout=10,check=True)
        return p.stdout.strip()
    except (OSError,subprocess.SubprocessError):return None

def preferred_hold_ready(private):
    """Read bounded approved sample bytes, never credentials or arbitrary paths."""
    folder=private/"engage-transfer-audio"
    if not protected(folder,stat.S_ISDIR):return False
    try:
        d=os.open(folder,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            fd=os.open("hold-soft-piano-v1.wav",os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=d)
            with os.fdopen(fd,"rb") as stream:
                s=os.fstat(stream.fileno())
                if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:return False
                raw=stream.read(330001)
        finally:os.close(d)
        if hashlib.sha256(raw).hexdigest()!="070e2a36e66d2aff9f966f3dd9e898e3d77fdf2e863e834a87f7526204964c22":return False
        with wave.open(io.BytesIO(raw),"rb") as w:
            return (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())==(1,2,8000,120000,"NONE")
    except (OSError,ValueError,EOFError,wave.Error):return False

def report(bench,site):
    if not isinstance(site,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}",site) or ".." in site or site.endswith("."):
        raise ValueError("Exact site name required")
    bench=Path(bench).resolve(strict=True)
    app=bench/"apps"/"abenext_engage"
    sites=bench/"sites"
    root=sites/site
    private=root/"private"
    if root.is_symlink() or private.is_symlink():
        raise ValueError("Symlinked site/private directory requires reviewed handling")
    listed=False
    try:
        # apps.txt is a non-secret list of app names, not a site database query.
        listed="abenext_engage" in (sites/"apps.txt").read_text().splitlines()
    except OSError:pass
    key=private/"engage-live-artifact.key"
    key_meta=protected(key,stat.S_ISREG) and key.lstat().st_size==32
    commit=git(app,"rev-parse","--verify","HEAD")
    dirty=git(app,"status","--porcelain","--untracked-files=normal")
    checks={
        "app_checkout":app.is_dir() and bool(commit),
        "clean_checkout":dirty=="",
        "site_config_present":(root/"site_config.json").is_file(),
        "bench_app_listed":listed,
        "private_directory":private.is_dir(),
        "private_python":(private/"engage-e1-venv/bin/python").is_file(),
        "artifact_key_metadata":key_meta,
        "protected_audio_directory":protected(private/"engage-transfer-audio",stat.S_ISDIR),
        "preferred_hold_sample_matches":preferred_hold_ready(private),
        "stop_switch_present":os.path.lexists(private/"engage-live-stop"),
    }
    return {"site":site,"commit":commit if commit and re.fullmatch(r"[0-9a-f]{40,64}",commit) else None,
        "checks":checks,"site_app_installation_verified":False,"ci_verified":False,
        "audio_approval_verified":False,"signed_entitlement_verified":False,
        "production_transfer_admission_verified":False,"actual_uat_verified":False,
        "provider_calls":0,"configuration_changes":0,
        "note":"Metadata only. No local checks establish live readiness. Confirm exact site installation, CI and UAT separately."}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bench",required=True,type=Path)
    p.add_argument("--site",required=True)
    a=p.parse_args()
    print(json.dumps(report(a.bench,a.site),indent=2))
