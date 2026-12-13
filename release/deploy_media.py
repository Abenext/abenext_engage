"""Deploy a prepared standby media service on a conventional Linux Bench.

Run as bench owner, with an administrator explicitly authorizing sudo. Never
called by a web request. Only the selected HTTPS vhost and Supervisor group
are changed. Requires a coordinated maintenance window: no concurrent nginx
generation, other config editors, or Engage dispatch.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.request

from live_service_plan import plan
from nginx_site_patch import patch


def run(*args, data=None):
    return subprocess.run(list(map(str, args)), input=data, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          check=True, timeout=60).stdout


def sudo(*args, data=None):
    return run("sudo", *args, data=data)


def read_root(path):
    return sudo("cat", "--", path)


def exists_root(path):
    result = subprocess.run(["sudo", "test", "-e", str(path)], timeout=15)
    if result.returncode not in (0, 1):
        raise RuntimeError("Cannot inspect privileged path")
    return result.returncode == 0


def replace_config(path, content):
    # Caller retains a separate backup. Preserve ownership/mode, and replace
    # the resolved regular file atomically, not the original nginx symlink.
    temp = sudo("mktemp", str(path.parent / ".engage-nginx-XXXXXXXX")).strip()
    try:
        sudo("cp", "--preserve=all", "--", path, temp)
        sudo("tee", temp, data=content)
        sudo("mv", "-T", "--", temp, path)
    finally:
        sudo("rm", "-f", "--", temp)


def health(site, port, version, public=False):
    if public:
        raw = run("curl", "--fail", "--silent", "--show-error", "--max-time", "8",
                  "--noproxy", "*", "--resolve", site + ":443:127.0.0.1",
                  "https://" + site + "/engage-live/health")
    else:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open("http://127.0.0.1:" + str(port) + "/engage-live/health", timeout=3) as res:
            raw = res.read(4096)
    result = json.loads(raw)
    if (result.get("service"), result.get("site"), result.get("version"),
        result.get("mode"), result.get("live_enabled")) != (
            "abenext-engage-media", site, version, "production", False):
        raise RuntimeError("Unexpected or enabled media service")
    return result


def wait_health(site, port, version):
    for _ in range(15):
        try:
            return health(site, port, version)
        except (OSError, ValueError, RuntimeError):
            time.sleep(1)
    raise RuntimeError("Standby health verification failed")


def deploy(bench, site, *, apply=False, nginx_config="/etc/nginx/conf.d/frappe-bench.conf"):
    if os.geteuid() == 0:
        raise PermissionError("Run as the bench owner; sudo is explicit")
    bench = Path(bench).resolve(strict=True)
    from abenext_engage.live_runtime_policy import site_name
    site_name(site)
    if site == "abenext.com" or site != site.lower():
        raise ValueError("Exact client hostname required")
    root = bench / "sites" / site
    config = json.loads((root / "site_config.json").read_text())
    if config.get("abenext_engage_live_runtime_enabled"):
        raise RuntimeError("Disable active runtime through approved maintenance first")
    port = config.get("abenext_engage_live_media_port")
    p = plan(bench, site, port, central_standby=True)
    if root.stat().st_uid != os.getuid():
        raise PermissionError("Site owner required")
    from abenext_engage import __version__
    program = p["program"]
    dest = Path("/etc/supervisor/conf.d") / (program + ".conf")
    with os.fdopen(os.open(bench / "sites/.abenext-engage-deploy.lock",
                          os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if apply:
            subprocess.run(["sudo", "-v"], check=True, timeout=120)
        sudo("true")
        nginx = Path(sudo("readlink", "-f", "--", nginx_config).strip())
        sudo("test", "-f", nginx)
        # Only edit a loaded config, not an arbitrary similarly named file.
        dump = sudo("nginx", "-T")
        if "# configuration file " + str(nginx_config) + ":" not in dump and "# configuration file " + str(nginx) + ":" not in dump:
            raise ValueError("Selected nginx configuration is not loaded")
        original = read_root(nginx)
        candidate = patch(original, site, port)
        present = exists_root(dest)
        if present and read_root(dest) != p["supervisor"]:
            raise RuntimeError("Existing Supervisor configuration differs")
        report = {"site": site, "port": port, "program": program,
                  "supervisor_exists": present, "nginx_change": candidate != original,
                  "applied": False}
        if not apply:
            return report
        sudo("nginx", "-t")
        # A new service must have an unused port. Existing matching service is
        # adopted only after proving it is already in standby.
        if present:
            wait_health(site, port, __version__)
        else:
            import socket
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", port))
        backup = sudo("mktemp", "-d", "/var/backups/abenext-engage-XXXXXXXX").strip()
        sudo("cp", "--preserve=all", "--", nginx, Path(backup) / "nginx.before")
        added = changed = False
        try:
            if not present:
                if exists_root(dest):
                    raise RuntimeError("Supervisor configuration changed concurrently")
                temp = sudo("mktemp", "/etc/supervisor/conf.d/.engage-XXXXXXXX").strip()
                try:
                    sudo("tee", temp, data=p["supervisor"])
                    sudo("chmod", "0644", temp)
                    # Hard-link creation fails rather than overwriting existing configuration.
                    sudo("ln", "--", temp, dest)
                    added = True
                finally:
                    sudo("rm", "-f", "--", temp)
                sudo("supervisorctl", "reread")
                sudo("supervisorctl", "update", program)
            wait_health(site, port, __version__)
            if read_root(nginx) != original:
                raise RuntimeError("Nginx configuration changed concurrently")
            if candidate != original:
                changed = True
                replace_config(nginx, candidate)
                sudo("nginx", "-t")
                sudo("systemctl", "reload", "nginx")
            health(site, port, __version__, public=True)
            return {**report, "applied": True, "backup": backup,
                    "local_health": True, "https_health": True, "live_enabled": False}
        except BaseException:
            errors = []
            if changed:
                try:
                    current = read_root(nginx)
                    if current not in (original, candidate):
                        raise RuntimeError("Concurrent nginx change; manual recovery required")
                    if current == candidate:
                        replace_config(nginx, original)
                    sudo("nginx", "-t")
                    sudo("systemctl", "reload", "nginx")
                except Exception as exc:
                    errors.append("nginx: " + type(exc).__name__)
            if added:
                try:
                    if read_root(dest) != p["supervisor"]:
                        raise RuntimeError("Concurrent Supervisor change")
                    sudo("rm", "--", dest)
                    sudo("supervisorctl", "reread")
                    sudo("supervisorctl", "update", program)
                except Exception as exc:
                    errors.append("supervisor: " + type(exc).__name__)
            print(json.dumps({"deployment_failed": True, "backup": backup,
                              "rollback_errors": errors}), flush=True)
            raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bench", required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--nginx-config", default="/etc/nginx/conf.d/frappe-bench.conf")
    parser.add_argument("--apply-standby", action="store_true",
                        help="Explicit administrator-approved maintenance; no live dispatch")
    args = parser.parse_args()
    print(json.dumps(deploy(args.bench, args.site, apply=args.apply_standby,
                            nginx_config=args.nginx_config), sort_keys=True))


if __name__ == "__main__":
    main()
