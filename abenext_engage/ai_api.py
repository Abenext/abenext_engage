"""Administrator-only AI configuration; no live generation or secret submission."""
import json
import frappe
from abenext_engage.e2_api import require_admin
from abenext_engage.ai_policy import FIELDS, DEFAULTS, validate_settings
from abenext_engage.ai_provider_policy import catalog, validate_preference, PENDING
from abenext_engage import ai_credentials
from abenext_engage.provider_credentials import enabled

DT="ABX Engage AI Settings"


def require_schema():
    require_admin()
    if not frappe.db.exists("DocType",DT):
        frappe.throw("AI settings schema unavailable; complete targeted upgrade")


def public_preference(doc):
    return validate_preference({key:doc.get(key) or DEFAULTS[key] for key in FIELDS})


def public_settings(doc):
    # Legacy runtime callers must never route another provider to OpenAI.
    return validate_settings(public_preference(doc))


@frappe.whitelist(methods=["GET"])
def get_settings():
    require_schema()
    settings=public_preference(frappe.get_single(DT))
    supported=settings["ai_provider"]=="OpenAI"
    available=supported and enabled()
    from abenext_engage import gemini_setup, ai_profile_api
    return {"configuration_revision":3,"profiles":ai_profile_api.all_status(),"settings":settings,"providers":catalog(),"gemini_enabled":gemini_setup.enabled(),"gemini_credential":gemini_setup.credential_status(),"test_enabled":available,
            "credential":ai_credentials.status() if available else
            {"configured":False,"state":"Locked on this site" if supported else "Integration adapter pending"},
            "live_calls_enabled":False}


@frappe.whitelist(methods=["POST"])
def save_settings(values):
    require_schema()
    try:
        values=json.loads(values) if isinstance(values,str) else values
        clean=validate_preference(values)
    except (ValueError,TypeError) as exc:
        frappe.throw(str(exc))
    doc=frappe.get_single(DT)
    doc.update(clean)
    doc.save(ignore_permissions=True)
    return public_preference(doc)


@frappe.whitelist(methods=["POST"])
def test_connection(confirmation=None):
    require_schema()
    doc=frappe.get_single(DT)
    if public_preference(doc)["ai_provider"]!="OpenAI":
        return {"state":"Unverified","reason":"Selected provider adapter is not implemented","audio_sent":False,"call_placed":False}
    return ai_credentials.test(public_settings(doc),confirmation)
