import frappe

no_cache = 1


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/engage"
        raise frappe.Redirect
    if frappe.session.user != "Administrator":
        frappe.throw("E1 is restricted to the isolated test-site administrator", frappe.PermissionError)
    from abenext_engage.proof import test_gate
    test_gate()
    context.no_cache = 1
    context.attempts = frappe.get_all("ABX Engage Call Log", fields=["status", "carrier_status", "creation"], limit=1)
    return context
