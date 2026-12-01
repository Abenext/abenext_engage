"""Administrator-only synthetic case workflow. No carrier or scheduling action."""
import json
import frappe
from abenext_engage.agent_policy import valid_id
from abenext_engage.e2_policy import SPECS, validate_record, normalize_time


def require_admin():
    if frappe.session.user != "Administrator":
        frappe.throw("Engage workflow access restricted", frappe.PermissionError)
    if "abenext_engage" not in frappe.get_installed_apps():
        frappe.throw("Engage is not installed")


def spec_for(kind):
    if not isinstance(kind, str) or kind not in SPECS:
        frappe.throw("Unknown workflow record type")
    spec = SPECS[kind]
    if not frappe.db.exists("DocType", spec["doctype"]):
        frappe.throw("Workflow schema unavailable; complete targeted upgrade")
    return spec


def validate_links(kind, values):
    for field, spec in SPECS[kind]["fields"].items():
        if spec["kind"] != "Link" or not values.get(field):
            continue
        target = spec["options"]
        if not frappe.db.exists(target, values[field]):
            raise ValueError("Linked record does not exist")
        if field in ("commitment", "call_review"):
            linked_contact = frappe.db.get_value(target, values[field], "contact")
            if linked_contact != values.get("contact"):
                raise ValueError("Linked record belongs to a different contact")


def record_fields(spec):
    return ["name", *spec["fields"], "modified"]


def public_row(doc, spec):
    row = {key: doc.get(key) for key in record_fields(spec)}
    if row.get("due_time") is not None:
        row["due_time"] = normalize_time(row["due_time"])
    return row


@frappe.whitelist(methods=["GET"])
def list_records(kind):
    require_admin()
    spec = spec_for(kind)
    rows = frappe.get_all(spec["doctype"], fields=record_fields(spec),
                          order_by="modified desc, name asc", limit_page_length=101)
    return {"rows": [public_row(row, spec) for row in rows[:100]], "truncated": len(rows) > 100}


@frappe.whitelist(methods=["GET"])
def link_options(kind):
    require_admin()
    spec = spec_for(kind)
    result = {}
    for key, field in spec["fields"].items():
        if field["kind"] != "Link":
            continue
        target = field["options"]
        if not frappe.db.exists("DocType", target):
            frappe.throw("Linked schema unavailable")
        label = {"ABX Engage Contact":"contact_name","ABX Engage Agent":"agent_name",
                 "ABX Engage Call Review":"review_title","ABX Engage Commitment":"subject"}[target]
        rows = frappe.get_all(target, fields=["name",label], order_by="modified desc, name asc", limit_page_length=101)
        result[key] = {"rows":[{"name":r.name,"label":r.get(label)} for r in rows[:100]],"truncated":len(rows)>100}
    return result


@frappe.whitelist(methods=["POST"])
def save_record(kind, values, name=None, expected_modified=None):
    require_admin()
    spec = spec_for(kind)
    try:
        if isinstance(values, str):
            values = json.loads(values)
        clean = validate_record(kind, values)
        validate_links(kind, clean)
        if name and not valid_id(name):
            raise ValueError("Invalid record ID")
    except (ValueError, TypeError) as exc:
        frappe.throw(str(exc))
    if name:
        doc = frappe.get_doc(spec["doctype"], name)
        if not expected_modified or str(doc.modified) != str(expected_modified):
            frappe.throw("Record changed; reload before editing")
        doc.update(clean)
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.get_doc({"doctype":spec["doctype"], **clean})
        doc.insert(ignore_permissions=True)
    return public_row(doc, spec)
