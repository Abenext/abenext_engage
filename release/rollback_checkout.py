"""Restore only the Git checkout; database, packages, assets and workers are not restored.
Run in a coordinated maintenance window with all consumers quiescent.
"""
import argparse
import fcntl
import json
import os
import re
import subprocess
from pathlib import Path
from recovery_report import report
from update_policy import journal, validate_scope


def eligible(state):
    if (not state["backup_completed"] or state["maintenance_completed"]
            or state["checkout_state"] != "target"
            or state["previous_commit"] == state["target_commit"]
            or state["last_event"] not in {"checkout_update_started", "checkout_updated", "failed"}):
        raise RuntimeError("Recovery state requires manual review")
    return state["previous_commit"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--journal", required=True)
    parser.add_argument("--confirm-quiescent-checkout-only", action="store_true")
    args = parser.parse_args()
    if (os.geteuid() == 0 or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]*", args.site)
            or ".." in args.site or args.site.lower().rstrip(".") == "abenext.com"):
        raise PermissionError("Client site and bench owner required")
    bench = Path(args.bench).resolve(strict=True)
    sites = bench / "sites"
    site = sites / args.site
    app = bench / "apps/abenext_engage"
    if any(p.is_symlink() for p in (sites, site, app, site / "site_config.json")):
        raise PermissionError("Unsafe site or app directory")
    if not (site / "site_config.json").is_file() or app.stat().st_uid != os.getuid():
        raise PermissionError("Expected existing site and owned app")
    def capture(*cmd, cwd=app):
        return subprocess.check_output(list(map(str, cmd)), cwd=cwd, text=True, timeout=120).strip()
    with os.fdopen(os.open(sites / ".abenext-engage-install.lock",
                          os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        current = capture("git", "rev-parse", "HEAD")
        state = report(site / "private", args.journal, args.site, current)
        previous = eligible(state)
        if capture("git", "status", "--porcelain"):
            raise RuntimeError("Dirty checkout; refusing rollback")
        if capture("git", "rev-parse", "--verify", previous + "^{commit}") != previous:
            raise RuntimeError("Previous revision unavailable")
        subprocess.run(["git", "merge-base", "--is-ancestor", previous, current],
                       cwd=app, check=True, timeout=60)
        inventory = {}
        for entry in sorted(sites.iterdir()):
            if not (entry / "site_config.json").is_file():
                continue
            if entry.is_symlink() or (entry / "site_config.json").is_symlink():
                raise PermissionError("Unsafe shared site")
            apps = json.loads(capture("bench", "--site", entry.name, "execute",
                                      "frappe.get_installed_apps", cwd=bench).splitlines()[-1])
            if not isinstance(apps, list):
                raise RuntimeError("Invalid site inventory")
            inventory[entry.name] = apps
        validate_scope(args.site, inventory)
        if not args.confirm_quiescent_checkout_only:
            print(json.dumps({"eligible": True, "applied": False, **state}, sort_keys=True))
            return
        directory = site / "private" / args.journal
        journal(directory, "checkout_rollback_started")
        try:
            # Preserve the updated branch and avoid destructive reset/clean.
            subprocess.run(["git", "switch", "--detach", previous], cwd=app, check=True, timeout=120)
            if capture("git", "rev-parse", "HEAD") != previous:
                raise RuntimeError("Rollback checkout mismatch")
            journal(directory, "checkout_rollback_completed")
        except BaseException as exc:
            journal(directory, "checkout_rollback_failed", error_type=type(exc).__name__)
            raise
        print(json.dumps({"checkout_restored": True, "commit": previous,
                          "database_restored": False, "runtime_restored": False,
                          "operator_review_required": True}, sort_keys=True))


if __name__ == "__main__":
    main()
