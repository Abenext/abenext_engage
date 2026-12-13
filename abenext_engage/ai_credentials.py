"""Masked CLI key storage and isolated no-audio session check."""
import getpass
import json
import subprocess
import sys
import warnings
from pathlib import Path
import frappe
from abenext_engage.provider_credentials import private_dir, read_cipher, store_cipher, gate
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.ai_policy import validate_key, validate_settings, CONFIRM

CONFIG_CONFIRM="ISOLATED_AI_TEST_CREDENTIALS"
CLEAR_CONFIRM="REMOVE_ISOLATED_AI_TEST_CREDENTIALS"


def key_path():
    return private_dir()/"engage-ai-test.enc"


def configure(confirmation=None):
    gate()
    if confirmation!=CONFIG_CONFIRM or not sys.stdin.isatty():
        raise RuntimeError("Explicit confirmation and interactive terminal required")
    if not frappe.conf.get("encryption_key"):
        raise RuntimeError("Existing protected site encryption key required")
    from frappe.utils.password import encrypt
    with attempt_lock(private_dir()):
        with warnings.catch_warnings():
            warnings.simplefilter("error",getpass.GetPassWarning)
            key=getpass.getpass("OpenAI dedicated test API key (hidden): ")
        try:
            store_cipher(key_path(),encrypt(validate_key(key)))
        except Exception:
            raise RuntimeError("Key storage failed; verify format and site encryption key") from None
    return {"configured":True,"live_calls_enabled":False}


def clear(confirmation=None):
    gate()
    if confirmation!=CLEAR_CONFIRM:
        raise RuntimeError("Explicit removal confirmation required")
    with attempt_lock(private_dir()):
        path=key_path()
        try:
            read_cipher(path)
            path.unlink()
        except FileNotFoundError:
            pass
    return {"configured":False}


def status():
    gate()
    try:
        read_cipher(key_path())
    except FileNotFoundError:
        return {"configured":False,"state":"Not configured"}
    except Exception:
        return {"configured":False,"state":"Credential file unavailable"}
    return {"configured":True,"state":"Encrypted key present; access not verified"}


def test(settings,confirmation):
    gate()
    if confirmation!=CONFIRM:
        raise ValueError("Explicit session-test authorization required")
    settings=validate_settings(settings)
    private=private_dir()
    python=private/"engage-e1-venv/bin/python"
    script=Path(frappe.get_app_path("abenext_engage")).parent/"media/ai_session_test.py"
    if not python.is_file() or not script.is_file() or not frappe.conf.get("encryption_key"):
        return {"state":"Unverified","reason":"Private runtime or site encryption key unavailable"}
    from frappe.utils.password import decrypt
    with attempt_lock(private):
        try:
            key=validate_key(decrypt(read_cipher(key_path())))
            # Key travels only in stdin, never arguments, env, logs or HTTP request.
            from abenext_engage.engage_license_api import licensed_verification,confirmed_ai_process
            result=licensed_verification("openai-session",settings,lambda:subprocess.run([str(python),str(script)],
                input=json.dumps({"key":key,"settings":settings}),text=True,
                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=35,check=True),confirmed_ai_process)
            verified=json.loads(result.stdout).get("verified") is True
        except Exception:
            verified=False
    return {"state":"Session configuration verified" if verified else "Unverified",
            "reason":"Selected model and voice acknowledged; no audio or response requested" if verified else "Check dedicated account access, model, voice and runtime",
            "audio_sent":False,"response_requested":False,"call_placed":False}
