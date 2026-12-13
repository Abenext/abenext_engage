"""Inspect an interrupted update; never reset source or restore customer data."""
import argparse
import json
import os
import re
import stat
import subprocess
from pathlib import Path
from update_policy import revision


def report(private, directory, site, current):
    revision(current)
    private = Path(private)
    if private.is_symlink() or not private.is_dir() or private.stat().st_uid != os.getuid():
        raise PermissionError("Expected site-owned private directory")
    if not re.fullmatch(r"engage-update-[a-zA-Z0-9_-]+", directory):
        raise ValueError("Expected exact recovery directory name")
    root = private / directory
    metadata = root.lstat()
    if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.getuid() or metadata.st_mode & 0o077:
        raise PermissionError("Unsafe recovery directory")
    fd = os.open(root / "journal.jsonl", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid() or metadata.st_mode & 0o077:
            raise PermissionError("Unsafe recovery journal")
        raw = stream.read(65537)
    if not raw or len(raw) > 65536 or not raw.endswith(b"\n"):
        raise ValueError("Incomplete or oversized recovery journal")
    rows = [json.loads(line) for line in raw.splitlines()]
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("Invalid journal records")
    begin = rows[0]
    if begin.get("event") != "begin" or begin.get("site") != site:
        raise ValueError("Journal site mismatch")
    previous = revision(begin.get("previous_commit"))
    target = revision(begin.get("commit"))
    events = [row.get("event") for row in rows]
    if events.count("begin") != 1:
        raise ValueError("Ambiguous recovery journal")
    return {
        "site": site,
        "previous_commit": previous,
        "target_commit": target,
        "current_commit": current,
        "checkout_state": "previous" if current == previous else "target" if current == target else "unexpected",
        "backup_completed": "backup_completed" in events,
        "maintenance_completed": events[-1] == "maintenance_completed",
        "last_event": events[-1],
        "automatic_restore": False,
        "live_acceptance": False,
        "operator_review_required": True,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bench", required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--journal", required=True)
    args = parser.parse_args()
    if (os.geteuid() == 0 or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]*", args.site)
            or ".." in args.site or args.site.lower().rstrip(".") == "abenext.com"):
        raise PermissionError("Client site and bench owner required")
    bench = Path(args.bench).resolve(strict=True)
    site = bench / "sites" / args.site
    app = bench / "apps/abenext_engage"
    if site.is_symlink() or app.is_symlink():
        raise PermissionError("Unsafe site or app directory")
    current = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=app, text=True, timeout=30).strip()
    print(json.dumps(report(site / "private", args.journal, args.site, current), sort_keys=True))


if __name__ == "__main__":
    main()
