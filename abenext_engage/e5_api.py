"""Read-only offline report counts and local plan scenarios; no billing or licensing writes."""
import datetime as dt
import json
import frappe
from abenext_engage.agent_policy import valid_id
from abenext_engage.e2_api import require_admin
from abenext_engage.e5_policy import PLAN_FIELDS, REPORTS, date_range, report_group, validate_plan

DT = "ABX Engage Plan Draft"
FIELDS = ["name", *PLAN_FIELDS, "modified"]


def require_plan():
    require_admin()
    if not frappe.db.exists("DocType", DT):
        frappe.throw("Plan draft schema unavailable; complete targeted upgrade")


def public_plan(doc):
    return {key:doc.get(key) for key in FIELDS}


@frappe.whitelist(methods=["GET"])
def report(start=None, end=None):
    require_admin()
    from frappe.utils import nowdate, get_system_timezone
    if start is None and end is None:
        end=nowdate()
        start=end[:7]+"-01"
    try:
        lower,upper=date_range(start,end)
    except ValueError as exc:
        frappe.throw(str(exc))
    results={}
    for key,doctype,field,categories in REPORTS:
        if not frappe.db.exists("DocType",doctype):
            results[key]={"total":None,"breakdown":{}}
            continue
        results[key]=report_group(frappe.db.count,doctype,field,categories,lower,upper)
    return {"start":start,"end":end,"timezone":get_system_timezone(),
            "generated_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
            "groups":results,"mode":"Offline test records",
            "live_voice_minutes":None,"billable_chat_units":None,"actual_charges":None,
            "license_status":"Not verified for Engage","commercial_enabled":False}
