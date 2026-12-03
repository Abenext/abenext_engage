"""Build an executable ZIP from a committed Git tree, never working files."""
import argparse
import hashlib
import io
import json
import subprocess
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

APP = "abenext_engage"
VERSION = "0.1.105"


def git(*args):
    return subprocess.check_output(["git", *args])


def build(ref, destination):
    commit = git("rev-parse", "--verify", ref + "^{commit}").decode().strip()
    archive = git("archive", "--format=tar", commit)
    files = {}
    with tarfile.open(fileobj=io.BytesIO(archive)) as source:
        for member in source:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("Unsafe source path")
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("Nonregular source entry")
            files[str(path)] = source.extractfile(member).read()
    if files["abenext_engage/__init__.py"].decode().strip() != '__version__ = "' + VERSION + '"':
        raise ValueError("Version mismatch")
    payload = {APP + "/" + path: value for path, value in files.items() if not path.startswith(".github/")}
    payload["__main__.py"] = files["release/install.py"]
    manifest = {"app": APP, "version": VERSION, "commit": commit,
                "files": {path: hashlib.sha256(value).hexdigest() for path, value in sorted(payload.items())}}
    payload["MANIFEST.json"] = json.dumps(manifest, indent=2, sort_keys=True).encode()
    destination.mkdir(parents=True, exist_ok=True)
    out = destination / ("Abenext_Engage_Dev_v" + VERSION + ".zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path, value in sorted(payload.items()):
            info = zipfile.ZipInfo(path, (2026, 12, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, value)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_suffix(".zip.sha256").write_text(digest + "  " + out.name + "\n")
    print(commit, digest, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--output", type=Path, default=Path("dist"))
    args = parser.parse_args()
    build(args.ref, args.output)
