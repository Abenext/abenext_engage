"""Only sanitized state and explicitly authorized account reads are exposed over HTTP."""
import frappe
from abenext_engage.provider_api import require_admin
from abenext_engage import provider_credentials as credentials


@frappe.whitelist(methods=["GET"])
def capability():
    require_admin()
    return {"enabled":credentials.enabled(),"adapter":"Twilio account read","live_calls_enabled":False}


@frappe.whitelist(methods=["GET"])
def credential_status(name):
    require_admin()
    return credentials.status(name)


@frappe.whitelist(methods=["POST"])
def test_connection(name,confirmation=None):
    require_admin()
    return credentials.test(name,confirmation)
