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


@frappe.whitelist(methods=["POST"])
def delete_provider(name, expected_modified, confirmation=None):
    require_admin()
    if not valid_id(name) or confirmation != "DELETE_PROVIDER_DRAFT":
        frappe.throw("Explicit provider deletion confirmation required")
    from abenext_engage.provider_credentials import private_dir
    from abenext_engage.e1_policy import attempt_lock
    from abenext_engage.provider_delete_policy import credentials_present
    private = private_dir()
    with attempt_lock(private):
        # Lock the actual database row using the v15/v16 database API.
        row = frappe.db.get_value(DT, name, ["status", "modified"], as_dict=True, for_update=True)
        if not row:
            return {"deleted": False, "reason": "Connection no longer exists. Refresh the list."}
        doc = row
        if doc.status != "Draft" or str(doc.modified) != str(expected_modified):
            return {"deleted": False, "reason": "Connection changed or is not a draft. Refresh before deleting."}
        if credentials_present(private, name):
            return {"deleted": False, "reason": "Remove the stored credentials before deleting this connection."}
        if frappe.db.exists("DocType", "ABX Engage Agent") and frappe.db.exists("ABX Engage Agent", {"provider_connection": name}):
            return {"deleted": False, "reason": "Unlink this connection from its AI agents before deleting."}
        try:
            frappe.delete_doc(DT, name, ignore_permissions=True)
        except frappe.LinkExistsError:
            frappe.db.rollback()
            return {"deleted": False, "reason": "Connection is linked to another record. Remove the link first."}
        except frappe.ValidationError:
            frappe.db.rollback()
            return {"deleted": False, "reason": "Deletion blocked by document validation. Check linked records and stored credentials."}
        frappe.db.commit()
        return {"deleted": True, "name": name}


@frappe.whitelist(methods=["GET"])
def deletion_status(name):
    """Read-only diagnostic; does not delete or grant additional permissions."""
    require_admin()
    if not valid_id(name):
        frappe.throw("Invalid provider ID")
    from abenext_engage.provider_credentials import private_dir
    from abenext_engage.provider_delete_policy import credentials_present
    row = frappe.db.get_value(DT, name, ["status", "modified"], as_dict=True)
    if not row:
        return {"eligible": False, "reason": "Connection not found"}
    if row.status != "Draft":
        return {"eligible": False, "reason": "Only draft connections may be deleted"}
    if credentials_present(private_dir(), name):
        return {"eligible": False, "reason": "Remove stored credentials first"}
    if frappe.db.exists("DocType", "ABX Engage Agent") and frappe.db.exists("ABX Engage Agent", {"provider_connection": name}):
        return {"eligible": False, "reason": "Unlink the AI agent first"}
    return {"eligible": True, "reason": "Local checks passed; final framework link checks apply"}
