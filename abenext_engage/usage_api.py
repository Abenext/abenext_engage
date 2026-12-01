"""Read-only isolated test meter and noncommercial cost scenario."""
import frappe
from abenext_engage.e2_api import require_admin
from abenext_engage.e5_policy import date_range
from abenext_engage.usage_policy import aggregate,estimate,MAX_RECORDS


def review_allowed():
    flag=frappe.conf.get("abenext_engage_usage_review")
    return (frappe.local.site.lower().rstrip(".")!="abenext.com"
            and set(frappe.get_installed_apps())=={"frappe","abenext_engage"}
            and frappe.session.user=="Administrator" and type(flag) is int and flag==1)


@frappe.whitelist(methods=["GET"])
def report(start=None,end=None):
    require_admin()
    isolated=review_allowed()
    from abenext_engage.chat_test_api import site_chat_enabled
    if not isolated and not site_chat_enabled():
        return {"available":False,"reason":"Authorized preview usage review is locked on this site","commercial_enabled":False}
    from frappe.utils import nowdate,get_system_timezone
    if start is None and end is None:
        end=nowdate()
        start=end[:7]+"-01"
    try:
        lower,upper=date_range(start,end)
    except ValueError as exc:
        frappe.throw(str(exc))
    for name in ("ABX Engage Call Log","ABX Engage Conversation"):
        if not frappe.db.exists("DocType",name):
            return {"available":False,"reason":"Usage schema unavailable","commercial_enabled":False}
    if not frappe.get_meta("ABX Engage Conversation").get_field("usage_json"):
        return {"available":False,"reason":"Conversation schema requires targeted update","commercial_enabled":False}
    filters=[["creation",">=",lower],["creation","<",upper]]
    calls=frappe.get_all("ABX Engage Call Log",fields=["metrics_json"],filters=filters,
                         order_by="creation asc, name asc",limit_page_length=MAX_RECORDS+1) if isolated else []
    chats=frappe.get_all("ABX Engage Conversation",fields=["usage_json"],filters=filters+[["mode","=","AI test"]],
                         order_by="creation asc, name asc",limit_page_length=MAX_RECORDS+1)
    return {**aggregate(calls,chats),"start":start,"end":end,"timezone":get_system_timezone(),
            "mode":"Observed test records only" if isolated else "Site-authorized fictional chat usage only","voice_scope":isolated,"actual_charges":None,"commercial_enabled":False}


@frappe.whitelist(methods=["POST"])
def cost_scenario(currency,voice_minutes,voice_rate,input_tokens,input_rate,output_tokens,output_rate):
    require_admin()
    try:
        return estimate(currency,voice_minutes,voice_rate,input_tokens,input_rate,output_tokens,output_rate)
    except ValueError as exc:
        frappe.throw(str(exc))
