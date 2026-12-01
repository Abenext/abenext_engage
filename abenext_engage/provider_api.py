"""Administrator-only provider connection drafts. No live integration."""
import frappe
from abenext_engage.agent_policy import valid_id
from abenext_engage.provider_policy import validate_provider

DT = "ABX Engage Voice Provider"
INPUT_FIELDS = ("connection_name", "voice_country", "voice_provider", "connection_type",
                "custom_country", "custom_provider", "sip_host", "sip_port", "sip_transport", "api_base_url")
FIELDS = ["name", *INPUT_FIELDS, "status", "modified"]


def require_admin():
    if frappe.session.user != "Administrator":
        frappe.throw("Engage provider access is restricted", frappe.PermissionError)
    if "abenext_engage" not in frappe.get_installed_apps() or not frappe.db.exists("DocType", DT):
        frappe.throw("Provider schema unavailable; complete the targeted upgrade")


def public_draft(doc):
    return {key: doc.get(key) for key in FIELDS}


@frappe.whitelist(methods=["GET"])
def list_providers():
    require_admin()
    rows = frappe.get_all(DT, fields=FIELDS, order_by="modified desc, name asc", limit_page_length=101)
    return {"rows": [public_draft(row) for row in rows[:100]], "truncated": len(rows) > 100}


@frappe.whitelist(methods=["POST"])
def save_provider(connection_name, voice_country, voice_provider, connection_type,
                  custom_country=None, custom_provider=None, sip_host=None, sip_port=None,
                  sip_transport=None, api_base_url=None, name=None, expected_modified=None):
    require_admin()
    try:
        values = validate_provider(connection_name, voice_country, voice_provider, connection_type,
                                   custom_country, custom_provider, sip_host, sip_port, sip_transport, api_base_url)
        if name and not valid_id(name):
            raise ValueError("Invalid provider draft ID")
    except ValueError as exc:
        frappe.throw(str(exc))
    if name:
        doc = frappe.get_doc(DT, name)
        if not expected_modified or str(doc.modified) != str(expected_modified):
            frappe.throw("Draft changed. Reload before editing.")
        doc.update(values)
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.get_doc({"doctype": DT, **values})
        doc.insert(ignore_permissions=True)
    return public_draft(doc)
