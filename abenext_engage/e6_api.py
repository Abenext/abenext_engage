"""Administrator-only non-secret preferences and read-only schema readiness."""
import json
import frappe
from abenext_engage import __version__
from abenext_engage.e2_api import require_admin
from abenext_engage.acceptance_policy import phases
from abenext_engage.testing_matrix import milestones
from abenext_engage.e6_policy import SETTINGS_FIELDS, DEFAULTS, DOCTYPES, ROUTES, validate_settings

DT="ABX Engage Settings"


def require_settings():
    require_admin()
    if not frappe.db.exists("DocType",DT):
        frappe.throw("Settings schema unavailable; complete targeted upgrade")


def public_settings(doc):
    return validate_settings({key:doc.get(key) or DEFAULTS[key] for key in SETTINGS_FIELDS})


@frappe.whitelist(methods=["GET"])
def get_settings():
    require_settings()
    return public_settings(frappe.get_single(DT))


@frappe.whitelist(methods=["POST"])
def save_settings(values):
    require_settings()
    try:
        if isinstance(values,str):
            values=json.loads(values)
        clean=validate_settings(values)
    except (ValueError,TypeError) as exc:
        frappe.throw(str(exc))
    doc=frappe.get_single(DT)
    doc.update(clean)
    doc.save(ignore_permissions=True)
    return public_settings(doc)


@frappe.whitelist(methods=["GET"])
def readiness():
    require_admin()
    checks=[]
    for doctype in DOCTYPES:
        exists=bool(frappe.db.exists("DocType",doctype))
        restricted=not bool(frappe.get_meta(doctype).permissions) if exists else False
        checks.append({"doctype":doctype,"installed":exists,"empty_permissions":restricted})
    from abenext_engage.install_setup import status as encryption_status
    from abenext_engage.common_voice_api import runtime
    try:
        runtime_present=runtime().is_file()
    except Exception:
        runtime_present=False
    return {"version":__version__,"installation":encryption_status(),"schemas":checks,"route_count":len(ROUTES),
            "commercial_enabled":False,"live_call_accepted":False,
            "customer_onboarding_enabled":False,"runtime_present":runtime_present,"phase_checks":phases(),"milestones":milestones(),"mode":"Administrator development preview"}
