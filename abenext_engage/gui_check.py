"""Read-only administrator GUI checks; no provider connection or call."""
from pathlib import Path
import frappe
from abenext_engage.e2_api import require_admin
from abenext_engage.release_check import verify
from abenext_engage.install_setup import runtime_health,status

CONTROLS=("studio-agent","turn-start","turn-stop","turn-rtp-test","telephone-wizard-check","telephone-wizard-in","telephone-wizard-out","telephone-wizard-consent","telephone-wizard-artifacts","gui-check-run","live-phone-check","live-phone-save","live-phone-outgoing","live-phone-start-outgoing","live-phone-incoming_mode","live-phone-outgoing_mode","live-outgoing-contacts","live-outgoing-preflight","live-license-check","live-license-save","live-license-verify","phone-test-number","phone-test-preflight","phone-test-in","phone-test-out","phone-test-stop","phone-test-refresh","phone-test-history","phone-test-english")
ASSETS=("engage.css","voice_turn.js","telephone_wizard.js","gui_check.js","live_phone.js","live_operator.js","live_license.js","telephone_test.js")

@frappe.whitelist(methods=["GET"])
def server_check():
    require_admin()
    from abenext_engage import __version__
    checks={name:False for name in ("schema_and_templates","studio_controls","initial_call_lock","source_assets","runtime","encryption")}
    try:
        report=verify()
        checks["schema_and_templates"]=report["structural_check"]=="passed"
        rendered=frappe.render_template((Path(frappe.get_app_path("abenext_engage"))/"www/engage_studio.html").read_text(),frappe._dict(test_enabled=False,attempts=[]))
        checks["studio_controls"]=all(rendered.count('id="'+name+'"')==1 for name in CONTROLS)
        checks["initial_call_lock"]=all('id="'+name+'" class="directory-open" disabled' in rendered for name in ("telephone-wizard-in","telephone-wizard-out","live-phone-start-outgoing","phone-test-in","phone-test-out"))
    except Exception:
        checks["schema_and_templates"]=False
    try:
        root=Path(frappe.get_app_path("abenext_engage"))/"public"
        checks["source_assets"]=all((root/name).is_file() for name in ASSETS)
        checks["runtime"]=runtime_health()["ready"]
        checks["encryption"]=status()["encryption_key_format_valid"]
    except Exception:
        checks["runtime"]=False
    return {"version":__version__,"passed":all(checks.values()),"checks":checks,"external_requests":0,"live_acceptance":False}
