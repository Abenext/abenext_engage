"""Optional same-site Connect integration; discovery only, not dispatch."""
import frappe


def _available():
    if frappe.session.user != "Administrator":
        frappe.throw("Administrator required", frappe.PermissionError)
    return "abenext_connect" in frappe.get_installed_apps()


@frappe.whitelist(methods=["GET"])
def customers():
    if not _available():
        return []
    from abenext_connect.customer_api import customers as source
    return [{"name": r["name"], "label": r["customer_name"]} for r in source() if r.get("enabled") == 1]


@frappe.whitelist(methods=["GET"])
def companies(customer):
    if not _available():
        return []
    if not isinstance(customer, str) or not customer or len(customer) > 140:
        frappe.throw("Explicit Connect customer required", frappe.ValidationError)
    if customer not in {r["name"] for r in customers()}:
        frappe.throw("Active Connect customer required", frappe.PermissionError)
    from abenext_connect.customer_api import companies as source
    return [{"name": r["name"], "label": r["company_name"]} for r in source(customer) if r.get("enabled") == 1]


@frappe.whitelist(methods=["GET"])
def channels(company_scope):
    if not _available():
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
