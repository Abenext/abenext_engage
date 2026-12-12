"""Admin-only local studio status and explicitly armed synthetic audio preview."""
import json
import os
import subprocess
import time
from pathlib import Path
import frappe
from abenext_engage.ai_api import require_schema, public_settings, DT
from abenext_engage.ai_credentials import status as key_status, key_path
from abenext_engage.provider_credentials import enabled, gate, private_dir, read_cipher
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.ai_policy import validate_key
from abenext_engage.voice_preview_policy import CONFIRM, validate_language, check_output

ARM_CONFIRM="ARM_ONE_SYNTHETIC_AUDIO_TEST"


def audio_enabled():
    flag=frappe.conf.get("abenext_engage_audio_preview")
    return enabled() and type(flag) is int and flag==1


def arm_path():
    return private_dir()/"engage-audio-preview.arm"


def arm(confirmation=None):
    """CLI only; one explicit 10-minute authorization, consumed before provider request."""
    gate()
    if not audio_enabled() or confirmation!=ARM_CONFIRM:
        raise RuntimeError("Explicit isolated audio test authorization required")
    with attempt_lock(private_dir()):
        fd=os.open(arm_path(),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"w") as stream:
            stream.write(str(int(time.time())+600))
            stream.flush()
            os.fsync(stream.fileno())
    return {"armed":True,"expires_in_seconds":600}


def is_armed():
    try:
        expiry=int(read_cipher(arm_path()))
        return time.time()<expiry<=time.time()+600
    except (OSError,ValueError):
        return False


def disarm(confirmation=None):
    gate()
    if confirmation!="DISARM_SYNTHETIC_AUDIO_TEST":
        raise RuntimeError("Explicit disarm confirmation required")
    with attempt_lock(private_dir()):
        try:
            read_cipher(arm_path())
            arm_path().unlink()
        except FileNotFoundError:
            pass
    return {"armed":False}


@frappe.whitelist(methods=["GET"])
def capability():
    require_schema()
    from abenext_engage.ai_api import public_preference
    preference=public_preference(frappe.get_single(DT))
    if preference["ai_provider"]!="OpenAI":
        return {"settings":preference,"enabled":False,"configured":False,"armed":False,"call_enabled":False,"reason":"Selected provider does not support this isolated OpenAI audio test."}
    settings=public_settings(frappe.get_single(DT))
    permitted=audio_enabled()
    return {"settings":settings,"enabled":permitted,
            "configured":key_status()["configured"] if permitted else False,
            "armed":is_armed() if permitted else False,"call_enabled":False}


@frappe.whitelist(methods=["POST"])
def run_preview(language,confirmation=None):
    require_schema()
    gate()
    if not audio_enabled() or confirmation!=CONFIRM:
        frappe.throw("Explicit isolated synthetic audio authorization required",frappe.PermissionError)
    language=validate_language(language)
    settings=public_settings(frappe.get_single(DT))
    private=private_dir()
    python=private/"engage-e1-venv/bin/python"
    script=Path(frappe.get_app_path("abenext_engage")).parent/"media/voice_preview.py"
    if not python.is_file() or not script.is_file() or not frappe.conf.get("encryption_key"):
        return {"verified":False,"reason":"Private runtime or site encryption key unavailable"}
    from frappe.utils.password import decrypt
    with attempt_lock(private):
        if not is_armed():
            return {"verified":False,"reason":"Operator must arm one test before running"}
        try:
            key=validate_key(decrypt(read_cipher(key_path())))
        except Exception:
            return {"verified":False,"reason":"Test credential unavailable"}
        # Consume the authorization before network access; no automatic retry.
        arm_path().unlink()
        try:
            from abenext_engage.engage_license_api import licensed_provider_call, confirmed_ai_process
            result=licensed_provider_call("engage.voice_preview",["isolated-voice",str(time.time_ns())],"isolated-preview",{"settings":settings,"language":language},lambda:subprocess.run([str(python),str(script)],input=json.dumps({"key":key,"settings":settings,"language":language}),
                text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=40,check=True),confirmed=confirmed_ai_process)
            turns=check_output(json.loads(result.stdout))
        except Exception:
            return {"verified":False,"reason":"Audio test not confirmed; reconcile charges before rearming"}
    return {"verified":True,"turns":turns,"language":language,"model":settings["realtime_model"],"voice":settings["voice"],
            "human_quality_verified":False,"call_placed":False}
