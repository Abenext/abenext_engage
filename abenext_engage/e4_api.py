"""Administrator-only synthetic knowledge and conversation workspace."""
import json
import frappe
from abenext_engage.agent_policy import valid_id
from abenext_engage.e2_api import require_admin
from abenext_engage.e4_policy import KNOWLEDGE_FIELDS, validate_knowledge, validate_query, reply

KNOW = "ABX Engage Knowledge"
CONV = "ABX Engage Conversation"
KF = ["name", *KNOWLEDGE_FIELDS, "modified"]
CF = ["name", "session_label", "language", "question", "answer", "match_status", "knowledge_source",
      "source_title", "source_modified", "mode", "creation"]


def require_schema():
    require_admin()
    for doctype in (KNOW, CONV):
        if not frappe.db.exists("DocType", doctype):
            frappe.throw("Knowledge schema unavailable; complete targeted upgrade")


def row(doc, fields):
    return {key: doc.get(key) for key in fields}


@frappe.whitelist(methods=["GET"])
def list_knowledge():
    require_schema()
    rows = frappe.get_all(KNOW, fields=KF, order_by="modified desc, name asc", limit_page_length=101)
    return {"rows": [row(item, KF) for item in rows[:100]], "truncated": len(rows)>100}


@frappe.whitelist(methods=["POST"])
def save_knowledge(values, name=None, expected_modified=None):
    require_schema()
    try:
        if isinstance(values, str):
            values = json.loads(values)
        clean = validate_knowledge(values)
        if name and not valid_id(name):
            raise ValueError("Invalid source ID")
    except (ValueError, TypeError) as exc:
        frappe.throw(str(exc))
    if name:
        doc = frappe.get_doc(KNOW, name)
        if not expected_modified or str(doc.modified) != str(expected_modified):
            frappe.throw("Source changed; reload before editing")
        doc.update(clean)
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.get_doc({"doctype": KNOW, **clean})
        doc.insert(ignore_permissions=True)
    return row(doc, KF)


@frappe.whitelist(methods=["POST"])
def ask(session_label, language, question):
    require_schema()
    try:
        session_label, language, question = validate_query(session_label, language, question)
    except ValueError as exc:
        frappe.throw(str(exc))
    filters = {"status": ["in", ["Ready", "Ready for Preview"]]}
    if language != "English + Urdu":
        filters["language"] = ["in", [language, "English + Urdu"]]
    sources = frappe.get_all(KNOW, filters=filters, fields=KF, order_by="modified desc, name asc", limit_page_length=101)
    # Never claim coverage when the bounded scan would miss eligible entries.
    if len(sources) > 100:
        frappe.throw("More than 100 eligible sources. Archive older entries before searching.")
    response = reply(question, language, sources)
    doc = frappe.get_doc({"doctype": CONV, "session_label":session_label,
                          "language":language, "question":question, **response})
    doc.flags.engage_offline_exchange = True
    doc.insert(ignore_permissions=True)
    return row(doc, CF)


@frappe.whitelist(methods=["GET"])
def list_conversations():
    require_schema()
    rows = frappe.get_all(CONV, fields=CF, order_by="creation desc, name asc", limit_page_length=101)
    return {"rows":[row(item, CF) for item in rows[:100]],"truncated":len(rows)>100}
