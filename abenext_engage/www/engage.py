import frappe

from abenext_engage.e1_policy import test_allowed
from abenext_engage.provider_catalog import CATALOG

no_cache = 1


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/engage"
        raise frappe.Redirect
    if frappe.session.user != "Administrator":
        frappe.throw("Engage development preview is restricted to Administrator", frappe.PermissionError)
    from abenext_engage import __version__
    from abenext_engage.e6_policy import asset_revision
    context.engage_version = __version__
    context.engage_asset_revision = asset_revision()
    context.no_cache = 1
    context.voice_catalog = CATALOG
    context.engage_csrf_token = frappe.sessions.get_csrf_token()
    context.test_enabled = frappe.local.site.lower().rstrip(".") != "abenext.com" and test_allowed(
        frappe.conf.get("abenext_engage_e1_test"),
        frappe.get_installed_apps(),
        frappe.session.user,
    )
    from abenext_engage.dashboard_status import summary
    context.engage_status = summary()
    context.attempts = []
    if context.test_enabled:
        context.attempts = frappe.get_all(
            "ABX Engage Call Log",
            fields=["status", "carrier_status", "creation"],
            limit=1,
        )
    return context
