"""Administrator-only offline agent draft storage. No provider or live actions."""
import frappe
from abenext_engage.agent_policy import validate_draft, valid_id

from abenext_engage.agent_connection import resolve_connection

DT = "ABX Engage Agent"
FIELDS = ["name", "modified", "agent_name", "language", "greeting", "instructions", "status", "voice_country", "custom_country", "voice_provider", "custom_provider", "provider_connection", "ai_provider", "ai_model", "ai_voice"]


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
    rows=[public_draft(row) for row in frappe.get_all(DT, fields=FIELDS, order_by="modified desc", limit_page_length=100)]
    from abenext_engage.agent_ai import resolve
    from abenext_engage.live_phone_api import load
    from abenext_engage.live_operator_api import runtime_state
    calling=None
    try:
        saved=load()
        if saved and runtime_state().get("live_enabled") is True:calling=saved["agent"]
    except Exception:pass
    for row in rows:
        # For the list only: which voice callers hear and whether this agent takes calls now.
        try:row["voice"]=resolve(row.get("ai_provider"))["ai_voice"] or ""
        except Exception:row["voice"]=""
        row["calling"]=row["name"]==calling
    return rows


@frappe.whitelist(methods=["POST"])
def save_agent(agent_name, language, greeting, instructions, name=None, voice_country=None,
               custom_country=None, voice_provider=None, custom_provider=None, provider_connection=None, ai_provider=None):
    require_admin()
    try:
        # Older clients cannot silently erase existing preferences.
        if name and not valid_id(name):
            raise ValueError("Invalid draft ID")
        existing = frappe.get_doc(DT, name) if name else None
        if existing and voice_country is None and voice_provider is None and custom_country is None and custom_provider is None:
            voice_country, custom_country, voice_provider, custom_provider = (existing.get(k) for k in ("voice_country", "custom_country", "voice_provider", "custom_provider"))
        if provider_connection is None and existing:
            provider_connection = existing.get("provider_connection")
        values = validate_draft(agent_name, language, greeting, instructions,
                                voice_country, custom_country, voice_provider, custom_provider)
        values = resolve_connection(provider_connection, values)
        from abenext_engage.agent_ai import resolve
        values.update(resolve(ai_provider if ai_provider is not None else existing.get("ai_provider") if existing else ""))
    except ValueError as exc:
        frappe.throw(str(exc))
    if name:
        doc = existing
        doc.update(values)
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.get_doc({"doctype": DT, **values})
        doc.insert(ignore_permissions=True)
    return public_draft(doc)


@frappe.whitelist(methods=["GET"])
def configured_ai_providers():
    require_admin()
    from abenext_engage.agent_ai import configured
    return configured()


@frappe.whitelist(methods=["POST"])
def delete_agent(name, expected_modified=None, confirmation=None):
    require_admin()
    if not valid_id(name) or confirmation != "DELETE_AGENT_DRAFT" or not expected_modified:
        frappe.throw("Explicit draft deletion confirmation required")
    from frappe.utils import get_datetime
    row = frappe.db.get_value(DT, name, ["status", "modified"], as_dict=True, for_update=True)
    if not row:
        return {"deleted": False, "reason": "Agent no longer exists. Refresh the list."}
    try:
        same_revision = get_datetime(row.modified) == get_datetime(expected_modified)
    except (ValueError, TypeError, OverflowError):
        same_revision = False
    if row.status != "Draft" or not same_revision:
        return {"deleted": False, "reason": "Agent changed or is not a draft. Refresh before deleting."}
    try:
        frappe.delete_doc(DT, name, ignore_permissions=True)
    except frappe.LinkExistsError:
        frappe.db.rollback()
        return {"deleted": False, "reason": "Agent is linked to another record. Remove the link before deleting."}
    except frappe.ValidationError:
        frappe.db.rollback()
        return {"deleted": False, "reason": "Deletion blocked by document validation. Check related records."}
    return {"deleted": True, "name": name}
