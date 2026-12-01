"""Administrator-only offline agent draft storage. No provider or live actions."""
import frappe
from abenext_engage.agent_policy import validate_draft, valid_id

DT = "ABX Engage Agent"
FIELDS = ["name", "agent_name", "language", "greeting", "instructions", "status"]


def require_admin():
    if frappe.session.user != "Administrator":
        frappe.throw("Engage draft access is restricted", frappe.PermissionError)
    if "abenext_engage" not in frappe.get_installed_apps():
        frappe.throw("Engage is not installed")
    if not frappe.db.exists("DocType", DT):
        frappe.throw("Agent schema not installed; run the documented targeted upgrade")


def public_draft(doc):
    return {field: doc.get(field) for field in FIELDS}


@frappe.whitelist(methods=["GET"])
def list_agents():
    require_admin()
    return [public_draft(row) for row in frappe.get_all(DT, fields=FIELDS, order_by="modified desc", limit_page_length=100)]


@frappe.whitelist(methods=["POST"])
def save_agent(agent_name, language, greeting, instructions, name=None):
    require_admin()
    try:
        values = validate_draft(agent_name, language, greeting, instructions)
        if name and not valid_id(name):
            raise ValueError("Invalid draft ID")
    except ValueError as exc:
        frappe.throw(str(exc))
    if name:
        doc = frappe.get_doc(DT, name)
        doc.update(values)
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.get_doc({"doctype": DT, **values})
        doc.insert(ignore_permissions=True)
    return public_draft(doc)
