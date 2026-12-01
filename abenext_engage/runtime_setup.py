"""Explicit existing-site runtime provisioning; never install from web requests."""
import os
import subprocess
import sys
from pathlib import Path
import frappe
from abenext_engage.provider_credentials import private_dir
from abenext_engage.e1_policy import attempt_lock

def ensure(confirmation=None):
    if frappe.session.user!="Administrator" or "abenext_engage" not in frappe.get_installed_apps() or getattr(frappe.local,"request",None):
        raise RuntimeError("Administrator CLI maintenance required")
    if confirmation!="AUTHORIZE_ENGAGE_RUNTIME_INSTALL":
        raise RuntimeError("Explicit runtime installation authorization required")
    private=private_dir()
    target=private/"engage-e1-venv"
    requirements=Path(frappe.get_app_path("abenext_engage")).parent/"media/requirements.txt"
    if not requirements.is_file() or target.is_symlink():
        raise RuntimeError("Unsafe runtime or missing committed requirements")
    with attempt_lock(private):
        python=target/"bin/python"
        if target.exists():
            if not python.is_file():raise RuntimeError("Incomplete runtime; inspect before recovery")
            created=False
        else:
            created=True
            subprocess.run([sys.executable,"-m","venv",str(target)],check=True,timeout=180)
            subprocess.run([str(python),"-m","pip","install","-r",str(requirements)],check=True,timeout=600)
        subprocess.run([str(python),"-m","pip","check"],check=True,timeout=60)
        verify="import importlib.metadata as m,sys; from pathlib import Path; pairs=[line.strip().split('==') for line in Path(sys.argv[1]).read_text().splitlines() if line.strip()]; assert all(m.version(n)==v for n,v in pairs), 'Runtime version mismatch'; import starlette,uvicorn,websockets,twilio"
        subprocess.run([str(python),"-c",verify,str(requirements)],check=True,timeout=60)
    return {"runtime_ready":True,"created":created,"live_calls_enabled":False}
