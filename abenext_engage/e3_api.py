"""Admin-only configuration and read-only queue previews. Never dispatch an action."""
import datetime as dt
import json
import frappe
from abenext_engage.agent_policy import valid_id
from abenext_engage.e2_api import require_admin
from abenext_engage.e3_policy import RULE_FIELDS, validate_rule, preview, OUTCOMES, due_utc

DT = "ABX Engage Automation Rule"
FOLLOW = "ABX Engage Follow Up"
FIELDS = ["name", *RULE_FIELDS, "modified"]
FOLLOW_FIELDS = ["name", "contact", "commitment", "call_review", "subject", "due_date", "due_time", "timezone", "status"]


def require_schema():
    require_admin()
    for doctype in (DT, FOLLOW, "ABX Engage Contact", "ABX Engage Commitment"):
        if not frappe.db.exists("DocType", doctype):
            frappe.throw("Automation schema unavailable; complete targeted upgrade")


def public_rule(doc):
    return {key: doc.get(key) for key in FIELDS}


def get_rule(name):
    if not valid_id(name):
        frappe.throw("Invalid rule ID")
    doc = frappe.get_doc(DT, name)
    return {key: doc.get(key) for key in RULE_FIELDS}


def context_record(row):
    data = dict(row)
    contact = frappe.db.get_value("ABX Engage Contact", data["contact"], ["contact_name", "status"], as_dict=True)
    data["contact_name"] = contact.get("contact_name") if contact else ""
    data["contact_status"] = contact.get("status") if contact else None
    if data.get("commitment"):
        commitment = frappe.db.get_value("ABX Engage Commitment", data["commitment"], ["contact", "status"], as_dict=True)
        data["commitment_status"] = commitment.get("status") if commitment and commitment.get("contact") == data["contact"] else None
    if data.get("call_review"):
        review=frappe.db.get_value("ABX Engage Call Review",data["call_review"],["contact","status","outcome"],as_dict=True)
        data["review_eligible"]=bool(review and review.contact==data["contact"] and review.status=="Reviewed" and review.outcome in ("Follow-up required","Commitment made"))
    return data


@frappe.whitelist(methods=["GET"])
def list_rules():
    require_schema()
    rows = frappe.get_all(DT, fields=FIELDS, order_by="modified desc, name asc", limit_page_length=101)
    return {"rows": [public_rule(row) for row in rows[:100]], "truncated": len(rows) > 100}


@frappe.whitelist(methods=["POST"])
def save_rule(values, name=None, expected_modified=None):
    require_schema()
    try:
        if isinstance(values, str):
            values = json.loads(values)
        values = validate_rule(values)
        if name and not valid_id(name):
            raise ValueError("Invalid rule ID")
    except (ValueError, TypeError) as exc:
        frappe.throw(str(exc))
    if name:
        doc = frappe.get_doc(DT, name)
        if not expected_modified or str(doc.modified) != str(expected_modified):
            frappe.throw("Rule changed; reload before editing")
        doc.update(values)
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.get_doc({"doctype": DT, **values})
        doc.insert(ignore_permissions=True)
    return public_rule(doc)


@frappe.whitelist(methods=["GET"])
def queue_preview(rule=None):
    require_schema()
    config = get_rule(rule) if rule else None
    now = dt.datetime.now(dt.timezone.utc)
    rows = frappe.get_all(FOLLOW, filters={"status": "Pending"}, fields=FOLLOW_FIELDS,
                          order_by="due_date asc, due_time asc, name asc", limit_page_length=101)
    result = []
    for row in rows[:100]:
        data = context_record(row)
        try:
            if config:
                plan = preview(data, config, now)
            else:
                from zoneinfo import ZoneInfo
                due = due_utc(data)
                blocked = data.get("contact_status") != "Active" or (data.get("commitment") and data.get("commitment_status") != "Pending") or (data.get("call_review") and not data.get("review_eligible"))
                plan = {"state": "Blocked" if blocked else "Due" if due <= now else "Scheduled",
                        "reason": "Contact or commitment is not eligible" if blocked else "Choose a rule in the list to authorize or simulate",
                        "scheduled_utc": due.isoformat(),
                        "scheduled_local": due.astimezone(ZoneInfo(data["timezone"])).isoformat()}
        except (ValueError, TypeError, KeyError, OverflowError):
            plan = {"state": "Blocked", "reason": "Invalid stored schedule", "scheduled_utc": None}
        result.append({"name": data["name"], "subject": data["subject"], "contact_name": data["contact_name"],
                       "due_date": str(data["due_date"]), "due_time": str(data["due_time"]),
                       "timezone": data["timezone"], **plan})
    result.sort(key=lambda row: (row["scheduled_utc"] is None, row["scheduled_utc"] or "", row["name"]))
    from abenext_engage.execution_api import callbacks_enabled,DT as EXECUTION
    from abenext_engage.execution_policy import LIVE_MODE
    live={}
    if result and frappe.db.exists("DocType",EXECUTION):
        jobs=frappe.get_all(EXECUTION,filters={"mode":LIVE_MODE,"follow_up":["in",[r["name"] for r in result]]},fields=["follow_up","state","reason"])
        live={r.follow_up:r for r in jobs}
    for item in result:
        job=live.get(item["name"])
        item["callback_state"]=job.state if job else None
        item["callback_reason"]=job.reason if job else None
    return {"rows": result, "truncated": len(rows) > 100, "as_of_utc": now.isoformat(), "mode": "Simulation only",
            "live_callbacks_enabled":bool(config and callbacks_enabled() and config["action_type"]=="Callback")}


@frappe.whitelist(methods=["GET"])
def retry_preview(rule, follow_up, outcome, retries_used=0):
    require_schema()
    if not valid_id(follow_up):
        frappe.throw("Invalid follow-up ID")
    config = get_rule(rule)
    row = frappe.db.get_value(FOLLOW, follow_up, FOLLOW_FIELDS, as_dict=True)
    if not row:
        frappe.throw("Follow-up not found")
    try:
        return preview(context_record(row), config, dt.datetime.now(dt.timezone.utc), outcome, retries_used)
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        frappe.throw(str(exc))
