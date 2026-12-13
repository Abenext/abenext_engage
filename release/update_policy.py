"""Pure validation and owner-only journal for approved Git updates."""
import json
import os
import re
import tempfile
from pathlib import Path


def revision(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("Exact commit SHA required")
    return value


def validate_scope(target, installed_by_site):
    """A shared checkout cannot be updated for just one of its consumers."""
    if target.lower().rstrip(".") == "abenext.com":
        raise PermissionError("Central owner site excluded")
    if target not in installed_by_site:
        raise ValueError("Target site not inspected")
    if "abenext_engage" not in installed_by_site[target]:
        raise ValueError("Engage must already be installed")
    if any("abenext_engage" in apps for site, apps in installed_by_site.items()
           if site != target):
        raise RuntimeError("Other sites use this Engage checkout; coordinated upgrade required")


def journal(directory, event, **details):
    """Append and fsync; never record credentials or database content."""
    directory = Path(directory)
    fd = os.open(directory / "journal.jsonl",
                 os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as stream:
        stream.write(json.dumps({"event": event, **details}, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def new_journal(private):
    private = Path(private)
    if private.is_symlink() or not private.is_dir() or private.stat().st_uid != os.getuid():
        raise PermissionError("Expected site-owned private directory")
    directory = Path(tempfile.mkdtemp(prefix="engage-update-", dir=private))
    return directory
