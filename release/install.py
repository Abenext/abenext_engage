"""Verified fresh ZIP install for isolated tests or explicitly authorized client previews. No commercial activation."""
import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

APP = "abenext_engage"
VERSION = "0.1.142"
NAME = "Abenext_Engage_Dev_v" + VERSION + ".zip"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_archive(archive, expected_sha, expected_commit):
    if sha(archive.read_bytes()) != expected_sha.lower():
        raise ValueError("Archive SHA-256 mismatch")
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        if len(names) != len(set(names)) or len(names) > 500 or sum(i.file_size for i in infos) > 20 * 1024**2:
            raise ValueError("Archive limits exceeded")
        for i in infos:
            p = PurePosixPath(i.filename)
            if p.is_absolute() or ".." in p.parts or str(p) != i.filename or "\\" in i.filename or i.is_dir() or stat.S_IFMT(i.external_attr >> 16) not in (0, stat.S_IFREG):
                raise ValueError("Unsafe archive member")
        m = json.loads(z.read("MANIFEST.json"))
        if (m["app"], m["version"], m["commit"]) != (APP, VERSION, expected_commit):
            raise ValueError("App/version/commit mismatch")
        if set(names) != set(m["files"]) | {"MANIFEST.json"}:
            raise ValueError("Manifest mismatch")
        if any(n != "__main__.py" and not n.startswith(APP + "/") for n in m["files"]):
            raise ValueError("Unexpected source path")
        files = {n: z.read(n) for n in m["files"]}
        if any(sha(v) != m["files"][n] for n, v in files.items()):
            raise ValueError("Source hash mismatch")
        return files


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--bench", required=True)
    p.add_argument("--site", required=True)
    p.add_argument("--sha256", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--check", action="store_true")
    p.add_argument("--stage-media-port", type=int, help="Verify transient locked listener and generate central standby plan")
    p.add_argument("--deploy-standby", action="store_true", help="Apply site-specific media deployment with administrator sudo approval")
    p.add_argument("--nginx-config", default="/etc/nginx/conf.d/frappe-bench.conf")
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--confirm-isolated-test", action="store_true")
    mode.add_argument("--confirm-client-preview", action="store_true")
    a = p.parse_args()
    if a.stage_media_port is not None and not 1024 <= a.stage_media_port <= 65535:
        p.error("Media port must be unprivileged")
    if a.deploy_standby and (not a.confirm_client_preview or a.stage_media_port is not None):
        p.error("Standby deployment requires client preview mode and automatic port selection")
    if not a.check and os.geteuid() == 0:
        p.error("Run as bench owner, not root")
    bench = Path(a.bench).resolve(strict=True)
    archive = Path(sys.argv[0]).absolute()
    apps, sites = bench / "apps", bench / "sites"
    site = sites / a.site
    python = bench / "env/bin/python"
    if a.site.lower().rstrip(".") == "abenext.com" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", a.site) or ".." in a.site or site.is_symlink() or not (site / "site_config.json").is_file():
        raise ValueError("Explicit existing test site required")
    if apps.is_symlink() or sites.is_symlink() or archive.is_symlink() or archive.resolve() != apps / NAME:
        raise ValueError("Upload the exact archive into bench/apps")
    if not re.fullmatch(r"[0-9a-f]{40}", a.commit) or not re.fullmatch(r"[0-9a-fA-F]{64}", a.sha256):
        raise ValueError("Expected commit and SHA-256 required")
    files = validate_archive(archive, a.sha256, a.commit)
    if not python.is_file() or not (apps / "frappe").is_dir() or not (sites / "apps.txt").is_file() or not shutil.which("bench"):
        raise ValueError("Invalid bench")
    if shutil.disk_usage(bench).free < 2 * 1024**3:
        raise ValueError("Insufficient disk space")
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    def capture(*args):
        return subprocess.check_output(list(map(str, args)), cwd=bench, env=env, text=True).strip()
    def preflight():
        if (apps / APP).exists() or (apps / APP).is_symlink() or APP in (sites / "apps.txt").read_text().split():
            raise ValueError("Fresh installation only; existing clone or registered app is never overwritten")
        if any((site / "private" / n).exists() for n in ("engage-e1-venv", "engage-e1.json")):
            raise ValueError("Previous proof materials exist")
        version = capture(python, "-c", "import frappe; print(frappe.__version__)").splitlines()[-1]
        if version.split(".")[0] not in {"15", "16"}:
            raise ValueError("Frappe v15/v16 only")
        installed = json.loads(capture("bench", "--site", a.site, "execute", "frappe.get_installed_apps").splitlines()[-1])
        if a.confirm_client_preview:
            if not isinstance(installed,list) or "frappe" not in installed or APP in installed:
                raise ValueError("Fresh Frappe client preview site required")
        elif set(installed) != {"frappe"}:
            raise ValueError("Clean Frappe-only test site required; client preview requires explicit mode")
        subprocess.run([str(python), "-c", "import sys,frappe; frappe.init(site=sys.argv[1],sites_path='.'); frappe.connect(); assert not frappe.db.exists('DocType','ABX Engage Call Log'); assert not frappe.db.exists('DocType','ABX Engage Agent'); assert not frappe.db.exists('DocType','ABX Engage Voice Provider'); assert not frappe.db.exists('DocType','ABX Engage Contact'); assert not frappe.db.exists('DocType','ABX Engage Call Review'); assert not frappe.db.exists('DocType','ABX Engage Commitment'); assert not frappe.db.exists('DocType','ABX Engage Follow Up'); assert not frappe.db.exists('DocType','ABX Engage Automation Rule'); assert not frappe.db.exists('DocType','ABX Engage Knowledge'); assert not frappe.db.exists('DocType','ABX Engage Conversation'); assert not frappe.db.exists('DocType','ABX Engage Plan Draft'); assert not frappe.db.exists('DocType','ABX Engage Settings'); assert not frappe.db.exists('DocType','ABX Engage AI Settings'); assert not frappe.db.exists('DocType','ABX Engage Execution'); assert not frappe.db.exists('Module Def','ABX Engage'); frappe.destroy()", a.site], cwd=sites, env=env, check=True)
        if any((apps / "frappe/frappe/www" / n).exists() for n in ("engage.html", "engage.py", "engage", "engage_providers.html", "engage_providers.py", "engage_provider_setup.html", "engage_provider_setup.py", "engage_agents.html", "engage_agents.py", "engage_studio.html", "engage_studio.py", "engage_history.html", "engage_history.py", "engage_contacts.html", "engage_contacts.py", "engage_reviews.html", "engage_reviews.py", "engage_commitments.html", "engage_commitments.py", "engage_followups.html", "engage_followups.py", "engage_automation.html", "engage_automation.py", "engage_queue.html", "engage_queue.py", "engage_knowledge.html", "engage_knowledge.py", "engage_chat.html", "engage_chat.py", "engage_conversations.html", "engage_conversations.py", "engage_reports.html", "engage_reports.py", "engage_billing.html", "engage_billing.py", "engage_plans.html", "engage_plans.py", "engage_licensing.html", "engage_licensing.py", "engage_settings.html", "engage_settings.py", "engage_onboarding.html", "engage_onboarding.py", "engage_ai_settings.html", "engage_ai_settings.py", "engage_execution.html", "engage_execution.py")):
            raise ValueError("Route collision")
        if a.confirm_client_preview:
            # Check conventional Frappe website routes in every installed app,
            # not just the framework. Dynamic route hooks still need operator review.
            routes=("engage","engage_providers","engage_provider_setup","engage_agents","engage_studio","engage_history","engage_contacts","engage_reviews","engage_commitments","engage_followups","engage_automation","engage_queue","engage_knowledge","engage_chat","engage_conversations","engage_reports","engage_billing","engage_plans","engage_licensing","engage_settings","engage_onboarding","engage_ai_settings","engage_execution")
            for name in installed:
                if not isinstance(name,str) or not re.fullmatch(r"[a-zA-Z0-9_]+",name):
                    raise ValueError("Unexpected installed app name")
                source=apps/name/name
                if not source.is_dir():
                    raise ValueError("Installed app source unavailable for route check")
                if any((source/"www"/(route+suffix)).exists() for route in routes for suffix in ("",".html",".py",".md")):
                    raise ValueError("Installed app website route collision")
        return version
    with os.fdopen(os.open(sites / ".abenext-engage-install.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        version = preflight()
        if a.check:
            print("PASS: commit, manifest, checksum, clean site, framework", version)
            return
        if not (a.confirm_isolated_test or a.confirm_client_preview):
            raise ValueError("Explicit installation authorization required")
        private = site / "private"
        private.mkdir(exist_ok=True)
        if private.is_symlink():
            raise ValueError("Unsafe private directory")
        recovery = Path(tempfile.mkdtemp(prefix="engage-install-", dir=private))
        tmp = Path(tempfile.mkdtemp(prefix=".engage-extract-", dir=apps))
        journal = recovery / "journal.txt"
        def log(message):
            print(message, flush=True)
            with journal.open("a") as f:
                f.write(message + "\n")
                f.flush()
                os.fsync(f.fileno())
        def cmd(*args,cwd=bench):
            log("RUN " + " ".join(map(str, args)))
            with (recovery / "commands.log").open("a") as f:
                subprocess.run(list(map(str, args)), cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, check=True, timeout=1800)
        try:
            (recovery / "begin.json").write_text(json.dumps({"commit": a.commit, "site": a.site, "app_existed": False, "venv_existed": False, "archive_sha256": a.sha256, "tmp": str(tmp)}))
            shutil.copy2(sites / "apps.txt", recovery / "apps.txt.before")
            shutil.copy2(site / "site_config.json", recovery / "site_config.json.before")
            log("BEGIN: " + str(recovery))
            cmd("bench", "--site", a.site, "backup", "--with-files")
            for n, value in files.items():
                if n.startswith(APP + "/"):
                    target = tmp / n
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(value)
            venv = private / "engage-e1-venv"
            cmd(python, "-m", "venv", venv)
            cmd(venv / "bin/python", "-m", "pip", "install", "-r", tmp / APP / "media/requirements.txt")
            cmd(venv / "bin/python", "-m", "pip", "install", "Jinja2==3.1.6")
            cmd(venv / "bin/python", "-m", "pip", "check")
            cmd(venv / "bin/python", "-c", "import starlette,uvicorn,websockets,twilio,pypdf,openpyxl,defusedxml")
            (tmp / APP).rename(apps / APP)
            cmd(python, "-m", "pip", "install", "--no-deps", "-e", apps / APP)
            with (sites / "apps.txt").open("a+") as f:
                f.seek(0)
                content = f.read()
                f.write(("\n" if content and not content.endswith("\n") else "") + APP + "\n")
            cmd("bench", "--site", a.site, "install-app", APP)
            cmd("bench", "--site", a.site, "execute", "abenext_engage.install_setup.ensure_ready", "--kwargs", '{"confirmation":"AUTHORIZED_ENGAGE_INSTALL_MAINTENANCE"}')
            cmd(venv / "bin/python", apps / APP / "media/prepare_live_storage.py", "--private", private, "--initialize")
            cmd("bench", "build", "--app", APP)
            cmd("bench", "--site", a.site, "set-config", "abenext_engage_e1_test", "0", "--parse")
            cmd("bench", "--site", a.site, "set-config", "abenext_engage_isolated_telephone_gui", "0", "--parse")
            if a.confirm_client_preview:
                cmd("bench", "--site", a.site, "execute", "abenext_engage.install_setup.enable_client_preview", "--kwargs", '{"confirmation":"AUTHORIZED_ENGAGE_CLIENT_PREVIEW"}')
            cmd("bench", "--site", a.site, "clear-cache")
            cmd("bench", "--site", a.site, "execute", "abenext_engage.release_check.verify")
            report = json.loads(capture("bench", "--site", a.site, "execute", "abenext_engage.gui_check.server_check").splitlines()[-1])
            if report.get("passed") is not True:
                raise RuntimeError("GUI structural checks failed; retain ZIP and recovery materials")
            # Offline suite requires private media dependencies, not Frappe's shared environment.
            cmd(venv / "bin/python", "-m", "unittest", "discover", "-s", "tests", "-v", cwd=apps / APP)
            for test in ("test_common_voice_playback.js", "test_engage_status.js"):
                cmd("node", apps / APP / "tests" / test, cwd=apps / APP)
            if a.stage_media_port is not None:
                script=apps / APP / "release/live_service_plan.py"
                cmd(venv / "bin/python",script,"--bench",bench,"--site",a.site,"--port",a.stage_media_port,"--smoke-locked")
                plan=json.loads(capture(venv / "bin/python",script,"--bench",bench,"--site",a.site,"--port",a.stage_media_port,"--central-standby"))
                (recovery / "media-supervisor.conf").write_text(plan["supervisor"])
                (recovery / "media-nginx.locations").write_text(plan["nginx_locations"])
                cmd("bench","--site",a.site,"set-config","abenext_engage_live_media_port",a.stage_media_port,"--parse")
                log("LOCKED MEDIA VERIFIED; standby Supervisor/Nginx plan saved for privileged review")
            for n, value in files.items():
                if n.startswith(APP + "/") and sha((apps / n).read_bytes()) != sha(value):
                    raise RuntimeError("Installed source mismatch")
            if a.deploy_standby:
                cmd("bench", "--site", a.site, "execute", "abenext_engage.install_setup.prepare_media", "--kwargs", '{"confirmation":"AUTHORIZED_ENGAGE_INSTALL_MAINTENANCE"}')
                log("Deploying standby media; administrator sudo approval required")
                subprocess.run([str(venv / "bin/python"), str(apps / APP / "release/deploy_media.py"),
                                "--bench", str(bench), "--site", a.site, "--nginx-config", a.nginx_config,
                                "--apply-standby"], cwd=bench, check=True, timeout=600)
            log("VERIFIED: installer and server GUI structural checks passed; authenticated browser and live call acceptance pending")
            if archive.is_symlink() or sha(archive.read_bytes()) != a.sha256.lower():
                raise RuntimeError("Archive changed; cleanup refused")
            shutil.rmtree(tmp)
            archive.unlink()
            log("SUCCESS: exact ZIP and extraction directory removed")
        except BaseException:
            log("FAILED: retain archive, source, backup and journal. See docs/RELEASE.md for explicit recovery.")
            raise


if __name__ == "__main__":
    main()
