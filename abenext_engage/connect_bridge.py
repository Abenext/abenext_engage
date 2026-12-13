"""Optional same-site Connect integration; discovery only, not dispatch."""
import frappe


@frappe.whitelist(methods=["GET"])
def channels(company_scope):
    if frappe.session.user != "Administrator":
        frappe.throw("Administrator required", frappe.PermissionError)
    if "abenext_connect" not in frappe.get_installed_apps():
        return {"available": False, "channels": [], "dispatch_enabled": False}
    if not isinstance(company_scope, str) or not company_scope.strip() or len(company_scope) > 140:
        frappe.throw("Explicit Connect company scope required", frappe.ValidationError)
    from abenext_connect.communications.api import channels as scoped_channels
    rows = scoped_channels(company_scope)
    # Only expose channel metadata from Connect's own scope-checked API.
    # Never copy provider secrets or infer permission to dispatch.
    return {"available": True, "dispatch_enabled": False,
            "channels": [{key: row.get(key) for key in
                          ("name", "provider", "identity", "revision", "provider_verified")}
                         for row in rows]}
