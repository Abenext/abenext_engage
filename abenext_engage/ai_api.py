"""Administrator-only AI configuration; no live generation or secret submission."""
import json
import frappe
from abenext_engage.e2_api import require_admin
from abenext_engage.ai_policy import FIELDS, DEFAULTS, validate_settings
from abenext_engage import ai_credentials
from abenext_engage.provider_credentials import enabled

DT="ABX Engage AI Settings"


def require_schema():
    require_admin()
    if not frappe.db.exists("DocType",DT):
        frappe.throw("AI settings schema unavailable; complete targeted upgrade")


def public_settings(doc):
    return validate_settings({key:doc.get(key) or DEFAULTS[key] for key in FIELDS})


@frappe.whitelist(methods=["GET"])
def get_settings():
    require_schema()
    return {"settings":public_settings(frappe.get_single(DT)),"test_enabled":enabled(),
            "credential":ai_credentials.status() if enabled() else {"configured":False,"state":"Locked on this site"}}


@frappe.whitelist(methods=["POST"])
def save_settings(values):
    require_schema()
    try:
        values=json.loads(values) if isinstance(values,str) else values
        clean=validate_settings(values)
    except (ValueError,TypeError) as exc:
        frappe.throw(str(exc))
    doc=frappe.get_single(DT)
    doc.update(clean)
    doc.save(ignore_permissions=True)
    return public_settings(doc)


@frappe.whitelist(methods=["POST"])
def test_connection(confirmation=None):
    require_schema()
    return ai_credentials.test(public_settings(frappe.get_single(DT)),confirmation)
