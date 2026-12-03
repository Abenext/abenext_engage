"""Administrator-only read access to existing-site live ledger. No dispatch."""
import base64
import frappe
from abenext_engage.e2_api import require_admin
from abenext_engage.provider_credentials import private_dir
from abenext_engage.live_call_ledger import Ledger
from abenext_engage.gemini_setup import protected_post

@frappe.whitelist(methods=["GET"])
def history():
    require_admin()
    ledger=Ledger(private_dir())
    if not ledger.path.exists():
        return {"rows":[]}
    return {"rows":ledger.history()}

@frappe.whitelist(methods=["POST"])
def artifact(request_id,kind,confirmation=None):
    require_admin()
    if not protected_post() or confirmation!="VIEW_PRIVATE_LIVE_ARTIFACT":
        frappe.throw("Explicit private artifact access required",frappe.PermissionError)
    try:
        data=Ledger(private_dir()).artifact(request_id,kind)
        return {"available":True,"kind":kind,"content":base64.b64encode(data).decode("ascii") if isinstance(data,bytes) else data}
    except Exception:
        return {"available":False}
