"""Existing-site locked installation verification; no calls or service configuration changes."""
import argparse
import subprocess
from pathlib import Path
import sys
import json

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--bench",required=True,type=Path)
    p.add_argument("--site",required=True)
    a=p.parse_args()
    import re
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*",a.site) or ".." in a.site:
        raise ValueError("Invalid site")
    bench=a.bench.resolve(strict=True)
    app=bench/"apps/abenext_engage"
    private=bench/"sites"/a.site/"private"
    python=private/"engage-e1-venv/bin/python"
    if not python.is_file() or private.is_symlink():raise ValueError("Private runtime required")
    subprocess.run([str(python),"-m","pip","check"],check=True,timeout=60)
    subprocess.run([str(python),"-m","unittest","discover","-s","tests","-p","test_live*.py","-v"],cwd=app,check=True,timeout=180)
    subprocess.run([str(python),str(app/"media/prepare_live_storage.py"),"--private",str(private),"--initialize"],check=True,timeout=30)
    print(json.dumps({"offline_live_tests":"passed","artifact_key_ready":True,"live_enabled":False,"next":"Start locked loopback service and run verify_locked_service.py; no calls."}))
if __name__=="__main__":main()
