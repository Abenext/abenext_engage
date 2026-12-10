"""Read-only administrator GUI checks; no provider connection or call."""
from pathlib import Path
import frappe
from abenext_engage.e2_api import require_admin
from abenext_engage.release_check import verify
from abenext_engage.install_setup import runtime_health,status

CONTROLS=("studio-agent","turn-start","turn-stop","turn-rtp-test","gui-check-run","live-phone-check","live-phone-save","live-phone-outgoing","live-phone-start-outgoing","live-phone-end-call","live-active-call","live-phone-incoming_mode","live-phone-outgoing_mode","live-outgoing-contacts","live-outgoing-preflight","live-license-check","live-license-save","live-license-verify")
ASSETS=("engage.css","voice_turn.js","gui_check.js","live_phone.js","live_operator.js","live_license.js")

@frappe.whitelist(methods=["GET"])
def server_check():
    require_admin()
    from abenext_engage import __version__
    checks={name:False for name in ("schema_and_templates","studio_controls","initial_call_lock","source_assets","runtime","encryption")}
    details={}
    try:
        report=verify()
        checks["schema_and_templates"]=report["structural_check"]=="passed"
    except RuntimeError as exc:
        reason=str(exc)
        # Only return known structural validation messages, not arbitrary exceptions.
        allowed=("Source schema inventory mismatch","Missing schema: ","Unexpected permissions: ","Missing or changed field: ","Workspace render failed: ")
        details["schema_and_templates"]=reason if reason.startswith(allowed) else "Structural validation failed. Check server logs."
    except Exception:
        details["schema_and_templates"]="Structural validation raised an unexpected error. Check server logs."
    try:
        rendered=frappe.render_template((Path(frappe.get_app_path("abenext_engage"))/"www/engage_studio.html").read_text(),frappe._dict(test_enabled=False,attempts=[]))
        missing=[name for name in CONTROLS if rendered.count('id="'+name+'"')!=1]
        checks["studio_controls"]=not missing
        if missing:
            details["studio_controls"]="Missing or duplicate controls: "+", ".join(missing)
        checks["initial_call_lock"]='id="live-phone-start-outgoing" class="directory-open" disabled' in rendered
        if not checks["initial_call_lock"]:
            details["initial_call_lock"]="Initial outgoing-call disabled attribute not confirmed."
    except Exception:
        details["studio_controls"]="Voice Studio template rendering failed."
        details["initial_call_lock"]="Not confirmed because Voice Studio template rendering failed."
    try:
        root=Path(frappe.get_app_path("abenext_engage"))/"public"
        checks["source_assets"]=all((root/name).is_file() for name in ASSETS)
        checks["runtime"]=runtime_health()["ready"]
        checks["encryption"]=status()["encryption_key_format_valid"]
    except Exception:
        checks["runtime"]=False
    from abenext_engage.e6_policy import asset_revision
    return {"version":__version__,"asset_revision":asset_revision(),"passed":all(checks.values()),"checks":checks,"details":details,"external_requests":0,"live_acceptance":False}
