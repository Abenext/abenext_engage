"""Read-only existing-site upgrade readiness. Does not pull, migrate or install."""
import subprocess
import re
from pathlib import Path
import frappe
from abenext_engage.e2_api import require_admin
from abenext_engage.release_check import verify
from abenext_engage.install_setup import status
from abenext_engage.common_voice_api import runtime
from abenext_engage import __version__

def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],text=True,timeout=15).strip()

def plan(target=None):
    require_admin()
    root=Path(frappe.get_app_path("abenext_engage")).parent
    target=target or "upstream/main"
    if target!="upstream/main" and (not isinstance(target,str) or not re.fullmatch(r"[a-f0-9]{40}",target)):
        raise ValueError("Use fetched upstream/main or exact commit SHA")
    head=git(root,"rev-parse","HEAD")
    commit=git(root,"rev-parse","--verify",target+"^{commit}")
    clean=not bool(git(root,"status","--porcelain"))
    ff=subprocess.run(["git","-C",str(root),"merge-base","--is-ancestor",head,commit],timeout=15,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
    paths=git(root,"diff","--name-only",head,commit,"--","abenext_engage/abx_engage/doctype/").splitlines()
    changed=git(root,"diff","--name-only",head,commit).splitlines()
    reloads=sorted({p.split("/")[3] for p in paths if re.fullmatch(r"abenext_engage/abx_engage/doctype/([a-z0-9_]+)/\1\.json",p)})
    return {"version":__version__,"head":head,"target":commit,"clean":clean,"fast_forward":ff,"changed_doctypes":reloads,"runtime_requirements_changed":"media/requirements.txt" in changed,"source_files_changed":len(changed),"runtime_present":runtime().is_file(),"encryption":status(),"structural":verify(),"writes":False,"automatic_upgrade":False,"backup_required":True,"all_sites_review_required":True}
