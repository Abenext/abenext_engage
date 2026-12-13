"""Operator maintenance for an existing committed Engage Git checkout.
Optional exact locally fetched fast-forward update. No arbitrary download,
schema migration or call activation.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
from update_policy import journal, new_journal, validate_scope

APP="abenext_engage"
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--bench",required=True)
    p.add_argument("--site",required=True)
    p.add_argument("--commit",required=True)
    p.add_argument("--confirm-maintenance",action="store_true")
    p.add_argument("--update-from",help="Exact current commit; target --commit must already be fetched and be a descendant")
    p.add_argument("--enable-client-preview",action="store_true")
    p.add_argument("--deploy-standby",action="store_true",help="Apply approved media and HTTPS standby deployment")
    p.add_argument("--nginx-config",default="/etc/nginx/conf.d/frappe-bench.conf")
    p.add_argument("--restart-bench",action="store_true",help="Explicitly authorize restarting every service on this bench")
    a=p.parse_args()
    if not a.confirm_maintenance or not re.fullmatch(r"[0-9a-f]{40}",a.commit) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*",a.site):
        raise ValueError("Explicit maintenance and exact committed revision required")
    if os.geteuid()==0 or a.site.lower().rstrip(".")=="abenext.com" or ".." in a.site:
        raise PermissionError("Run as bench owner for a client site only")
    bench=Path(a.bench).resolve(strict=True)
    app=bench/"apps"/APP
    site=bench/"sites"/a.site
    python=bench/"env/bin/python"
    if site.is_symlink() or app.is_symlink() or not (site/"site_config.json").is_file() or not python.is_file():
        raise ValueError("Expected existing bench, site and app checkout")
    def capture(*args,cwd=bench):
        return subprocess.check_output([str(x) for x in args],cwd=cwd,text=True).strip()
    def cmd(*args):
        print("RUN",*args,flush=True)
        subprocess.run([str(x) for x in args],cwd=bench,check=True,timeout=1800)
    with os.fdopen(os.open(bench/"sites/.abenext-engage-install.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600),"a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        current=capture("git","rev-parse","HEAD",cwd=app)
        if capture("git","status","--porcelain",cwd=app):
            raise ValueError("Clean checkout required")
        if a.update_from:
            from update_policy import revision
            revision(a.update_from)
            if current!=a.update_from:
                raise ValueError("Current revision differs from approved source")
            if capture("git","rev-parse","--verify",a.commit+"^{commit}",cwd=app)!=a.commit:
                raise ValueError("Target commit must already be fetched")
            subprocess.run(["git","merge-base","--is-ancestor",current,a.commit],cwd=app,check=True,timeout=60)
        elif current!=a.commit:
            raise ValueError("Exact committed checkout required")
        installed_by_site={}
        for entry in sorted((bench/"sites").iterdir()):
            if not (entry/"site_config.json").is_file():
                continue
            if entry.is_symlink() or (entry/"site_config.json").is_symlink():
                raise ValueError("Cannot safely inspect shared site")
            installed_by_site[entry.name]=json.loads(capture("bench","--site",entry.name,"execute","frappe.get_installed_apps").splitlines()[-1])
            if not isinstance(installed_by_site[entry.name],list):
                raise ValueError("Cannot determine site application inventory")
        validate_scope(a.site,installed_by_site)
        framework=capture(python,"-c","import frappe; print(frappe.__version__)").splitlines()[-1]
        if framework.split(".")[0] not in ("15","16"):
            raise ValueError("Frappe v15/v16 required")
        recovery=new_journal(site/"private")
        journal(recovery,"begin",site=a.site,commit=a.commit,previous_commit=current)
        print("Recovery journal:",recovery,flush=True)
        try:
            cmd("bench","--site",a.site,"backup","--with-files")
            journal(recovery,"backup_completed")
            if a.update_from and current!=a.commit:
                journal(recovery,"checkout_update_started")
                subprocess.run(["git","merge","--ff-only",a.commit],cwd=app,check=True,timeout=120)
                if capture("git","rev-parse","HEAD",cwd=app)!=a.commit:
                    raise RuntimeError("Updated checkout mismatch")
                journal(recovery,"checkout_updated")
            cmd(python,"-m","pip","install","--no-deps","-e",app)
            for method in ("ensure_ready","ensure_runtime","prepare_media"):
                cmd("bench","--site",a.site,"execute","abenext_engage.install_setup."+method,"--kwargs",'{"confirmation":"AUTHORIZED_ENGAGE_INSTALL_MAINTENANCE"}')
            if a.enable_client_preview:
                cmd("bench","--site",a.site,"execute","abenext_engage.install_setup.enable_client_preview","--kwargs",'{"confirmation":"AUTHORIZED_ENGAGE_CLIENT_PREVIEW"}')
            cmd("bench","build","--app",APP)
            cmd("bench","--site",a.site,"clear-cache")
            report=json.loads(capture("bench","--site",a.site,"execute","abenext_engage.gui_check.server_check").splitlines()[-1])
            if report.get("passed") is not True:
                raise RuntimeError("GUI structural checks failed; retain backup and inspect before restart: "+json.dumps(report,sort_keys=True))
            journal(recovery,"structural_checks_passed")
            if a.deploy_standby:
                cmd(python,app/"release/deploy_media.py","--bench",bench,"--site",a.site,"--nginx-config",a.nginx_config,"--apply-standby")
            if a.restart_bench:
                cmd("bench","restart")
            else:
                print("Shared bench restart not performed. Administrator must coordinate worker reload before acceptance.",flush=True)
            print("PASS: maintenance and structural checks; runtime acceptance still required. Open Voice Studio and Run GUI Checks. No live call tested.")
            journal(recovery,"maintenance_completed",restart_requested=a.restart_bench,live_acceptance=False)
        except BaseException as exc:
            journal(recovery,"failed",error_type=type(exc).__name__)
            print("Maintenance incomplete; retain backup and journal. Do not restore the database automatically.",flush=True)
            raise
if __name__=="__main__":
    main()
