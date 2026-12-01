"""Verify committed development package integrity in CI without installing it."""
import hashlib
import subprocess
from pathlib import Path
from install import validate_archive, NAME


def main():
    package=Path("dist")/NAME
    digest=package.with_suffix(".zip.sha256").read_text().split()[0]
    commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    files=validate_archive(package,digest,commit)
    # Reject a wrong checksum as an explicit negative control.
    bad="0"*64 if digest!="0"*64 else "1"*64
    try:
        validate_archive(package,bad,commit)
    except ValueError:
        pass
    else:
        raise RuntimeError("Incorrect digest accepted")
    print("Verified package manifest and",len(files),"source files at",commit)


if __name__=="__main__":
    main()
