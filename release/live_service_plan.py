"""Generate local supervisor and proxy plans, without installing or activating them."""
import argparse
import hashlib
import json
import os
import pwd
import re
import shlex
import sys
import socket
import subprocess
import time
import tempfile
import stat
import urllib.request
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage.live_runtime_policy import port,site_name

def plan(bench,site,listen,*,central_standby=False):
    site=site_name(site);listen=port(listen)
    bench=Path(bench).resolve(strict=True)
    app=bench/"apps/abenext_engage"
    root=bench/"sites"/site
    private=root/"private"
    python=private/"engage-e1-venv/bin/python"
    script=app/"media/live_service.py"
    if any(x.is_symlink() for x in (root,private,app)) or not (root/"site_config.json").is_file() or not python.is_file() or not script.is_file():
        raise ValueError("Existing Engage site and private runtime required")
    user=pwd.getpwuid(root.stat().st_uid).pw_name
    if user=="root" or not re.fullmatch(r"[A-Za-z0-9_-]+",user):
        raise ValueError("Non-root site owner required")
    args=[str(python),str(script),"--site",site,"--private",str(private),"--port",str(listen),*(["--production","--central-standby"] if central_standby else ["--locked"])]
    # Supervisor treats percent signs as interpolation and semicolons as comments.
    if any(not re.fullmatch(r"[A-Za-z0-9_./-]+",arg) for arg in args):
        raise ValueError("Unsupported deployment path")
    name="abenext-engage-live-"+site.replace(".","-")
    supervisor="\n".join(["[program:"+name+"]","command="+shlex.join(args),"directory="+str(bench),
        "user="+user,"autostart=true","autorestart=unexpected","startsecs=3","stopwaitsecs=15",
        "stopasgroup=true","killasgroup=true","redirect_stderr=true",
        "stdout_logfile="+str(bench/"logs"/(name+".log")),"stdout_logfile_maxbytes=2MB","stdout_logfile_backups=2",""])
    # Exact location blocks only; do not insert into nginx or replace existing configuration.
    blocks=[]
    for path in ("health","incoming","consent","artifact-consent","status","media"):
        lines=["location = /engage-live/"+path+" {","    proxy_pass http://127.0.0.1:"+str(listen)+";",
            "    proxy_http_version 1.1;","    proxy_set_header Host $host;",
            "    proxy_set_header X-Twilio-Signature $http_x_twilio_signature;",
            "    access_log off;","    client_max_body_size 16k;"]
        if path=="media":
            lines+=["    proxy_set_header Upgrade $http_upgrade;","    proxy_set_header Connection \"upgrade\";",
                    "    proxy_read_timeout 120s;","    proxy_send_timeout 120s;"]
        lines+=["}"]
        blocks.append("\n".join(lines))
    return {"program":name,"command":args,"supervisor":supervisor,"nginx_locations":"\n\n".join(blocks),
            "live_enabled":False,"configuration_changed":False}

def smoke_locked(bench,site,listen):
    """Start only a transient locked listener. No carrier or AI request."""
    p=plan(bench,site,listen)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",listen))
    proc=subprocess.Popen(p["command"],cwd=bench,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            if proc.poll() is not None:raise RuntimeError("Locked media startup failed")
            try:
                with opener.open("http://127.0.0.1:"+str(listen)+"/engage-live/health",timeout=1) as r:
                    if r.status==200:break
            except OSError:time.sleep(.2)
        else:raise RuntimeError("Locked media health not reached")
        script=Path(bench)/"apps/abenext_engage/media/verify_locked_service.py"
        subprocess.run([p["command"][0],str(script),"--site",site,"--port",str(listen)],check=True,timeout=30)
        return {"locked_service_verified":True,"external_calls":0}
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill();proc.wait()


def available_port(bench,site):
    """Reserve a candidate against other site configurations and bound TCP ports.

    Selection is a plan, not a socket reservation. The operator must verify it
    again when installing the service, including other benches on this host.
    """
    bench=Path(bench).resolve(strict=True)
    site=site_name(site)
    used=set()
    for root in (bench/"sites").iterdir():
        config=root/"site_config.json"
        if root.name==site or not config.is_file():continue
        data=json.loads(config.read_text())
        value=data.get("abenext_engage_live_media_port",18765)
        if isinstance(value,str) and value.isdecimal():value=int(value)
        used.add(port(value))
    offset=int(hashlib.sha256(site.encode()).hexdigest()[:8],16)%10000
    for i in range(10000):
        candidate=20000+(offset+i)%10000
        if candidate in used:continue
        with socket.socket() as sock:
            try:sock.bind(("127.0.0.1",candidate))
            except OSError:continue
            return candidate
    raise RuntimeError("No free Engage media port found")


def write_private(path,contents):
    """Atomic, owner-only plan output. Never overwrite an unsafe file."""
    path=Path(path)
    if os.path.lexists(path):
        s=path.lstat()
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
            raise RuntimeError("Unsafe existing deployment plan")
    fd,tmp=tempfile.mkstemp(prefix=".engage-media-plan-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            stream.write(contents);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.lexists(tmp):os.unlink(tmp)


def prepare(bench,site,listen):
    """Prepare a dormant central-only deployment. No root changes or calls."""
    site=site_name(site)
    if site.lower()=="abenext.com":raise ValueError("Owner production site excluded")
    bench=Path(bench).resolve(strict=True)
    if os.getuid()==0:raise PermissionError("Run as the bench owner")
    p=plan(bench,site,listen,central_standby=True)
    private=bench/"sites"/site/"private"
    for filename,contents in (("engage-media-supervisor.conf",p["supervisor"]),
                              ("engage-media-nginx.locations",p["nginx_locations"])):
        write_private(private/filename,contents)
    summary={"site":site,"port":listen,"program":p["program"],"mode":"central-standby",
             "prepared":True,"installed":False,"live_enabled":False}
    write_private(private/"engage-media-plan.json",json.dumps(summary,sort_keys=True)+"\n")
    return summary


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--bench",required=True);p.add_argument("--site",required=True)
    p.add_argument("--port",type=int,required=True)
    p.add_argument("--format",choices=["json","supervisor","nginx","command"],default="json")
    p.add_argument("--central-standby",action="store_true")
    p.add_argument("--smoke-locked",action="store_true")
    a=p.parse_args()
    if a.smoke_locked:
        if a.central_standby: p.error("Smoke test only supports locked service")
        print(json.dumps(smoke_locked(a.bench,a.site,a.port)));return
    result=plan(a.bench,a.site,a.port,central_standby=a.central_standby)
    print(json.dumps(result,indent=2) if a.format=="json" else
          shlex.join(result["command"]) if a.format=="command" else
          result["nginx_locations" if a.format=="nginx" else "supervisor"])

if __name__=="__main__":
    main()
