"""Show one saved credential to the Administrator who asks for it with the eye button.

Only on an explicit protected request, never in a status, list or page. The log records
that a credential was shown, not its value.
"""
import frappe
from abenext_engage.gemini_setup import protected_post

CONFIRM="SHOW_STORED_CREDENTIAL"


def _twilio(name):
    from abenext_engage import twilio_setup_api as api
    from abenext_engage.provider_credentials import check_provider
    api.gate()
    check_provider(name)
    return api.load(name)["token"]


def _account(name):
    from abenext_engage import common_account_api as api
    api.gate()
    api.row_for(name)
    return api.load(name)["values"]["secret"]


def _gemini(name):
    from abenext_engage import gemini_setup as api
    api.gate()
    return api.load()


def _ai_profile(name):
    from abenext_engage import ai_profile_api as api
    api.gate()
    return api.load(name)["key"]


KINDS={"twilio":_twilio,"account":_account,"gemini":_gemini,"ai_profile":_ai_profile}


@frappe.whitelist(methods=["POST"])
def show(kind,name=None,confirmation=None):
    from abenext_engage.agent_api import require_admin
    require_admin()
    if not protected_post() or confirmation!=CONFIRM or kind not in KINDS:
        frappe.throw("Protected administrator request required",frappe.PermissionError)
    try:value=KINDS[kind](name)
    except frappe.PermissionError:raise
    except Exception:return {"value":None}
    frappe.logger("abenext_engage",allow_site=True).info("Stored credential shown to %s: %s %s",frappe.session.user,kind,name or "")
    return {"value":value or None}
