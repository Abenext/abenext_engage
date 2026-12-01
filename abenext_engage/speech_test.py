"""CLI-only speech lab: explicit authorization, dedicated runtime and existing private key."""
import json
import subprocess
import sys
from pathlib import Path
import frappe
from abenext_engage.ai_api import require_schema, public_settings, DT
from abenext_engage.ai_credentials import key_path
from abenext_engage.provider_credentials import gate, private_dir, read_cipher
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.ai_policy import validate_key
from abenext_engage.speech_test_policy import CONFIRM
from abenext_engage.voice_preview_policy import validate_language


def run(language="English", confirmation=None):
    require_schema()
    gate()
    flag=frappe.conf.get("abenext_engage_speech_test")
    if type(flag) is not int or flag!=1 or confirmation!=CONFIRM or not sys.stdin.isatty():
        raise RuntimeError("Explicit isolated speech authorization and interactive terminal required")
    language=validate_language(language)
    settings=public_settings(frappe.get_single(DT))
    private=private_dir()
    python=private/"engage-e1-venv/bin/python"
    script=Path(frappe.get_app_path("abenext_engage")).parent/"media/speech_lab.py"
    if not python.is_file() or not script.is_file() or not frappe.conf.get("encryption_key"):
        raise RuntimeError("Private runtime or site encryption key unavailable")
    from frappe.utils.password import decrypt
    with attempt_lock(private):
        try:
            key=validate_key(decrypt(read_cipher(key_path())))
        except Exception:
            raise RuntimeError("Dedicated test key unavailable") from None
        try:
            result=subprocess.run([str(python),"-u",str(script)],input=json.dumps(
                {"key":key,"settings":settings,"language":language}),text=True,
                stderr=subprocess.DEVNULL,timeout=225,check=False)
        except (OSError,subprocess.TimeoutExpired,KeyboardInterrupt):
            raise RuntimeError("Speech lab stopped or uncertain; reconcile provider charges") from None
    return {"runtime_exit":result.returncode,"live_acceptance":"pending",
            "commercial_release":False,"call_placed":False}
