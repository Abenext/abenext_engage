"""Administrator-only reusable AI chat setup records."""
import json
import frappe
from abenext_engage.agent_policy import valid_id
from abenext_engage.e2_api import require_admin
from abenext_engage.e4_api import KNOW

DT="ABX Engage Chat Setup"
AGENT="ABX Engage Agent"
FIELDS=["name","setup_name","ai_agent","knowledge_source","language","status","modified"]
LANGUAGES={"English","Urdu","English + Urdu"}
STATUSES={"Active","Disabled"}

def require_schema():
    require_admin()
    for doctype in (DT,AGENT,KNOW):
        if not frappe.db.exists("DocType",doctype):
            frappe.throw("Chat Setup schema unavailable; run the site migration")

def clean_text(value,limit,label):
    if not isinstance(value,str):
        raise ValueError(label+" is required")
    value=" ".join(value.split())
    if not value or len(value)>limit:
        raise ValueError("Invalid "+label.lower())
    return value

def validate(values):
    if not isinstance(values,dict):
        raise ValueError("Invalid Chat Setup")
    expected={"setup_name","ai_agent","knowledge_source","language","status"}
    if set(values)!=expected:
        raise ValueError("Invalid Chat Setup fields")
    setup_name=clean_text(values["setup_name"],100,"Setup Name")
    ai_agent=values["ai_agent"]
    knowledge=values["knowledge_source"]
    language=values["language"]
    status=values["status"]
    if not valid_id(ai_agent) or not frappe.db.exists(AGENT,ai_agent):
        raise ValueError("Select a saved AI Agent")
    if not valid_id(knowledge) or not frappe.db.exists(KNOW,knowledge):
        raise ValueError("Select a saved Knowledge Source")
    if language not in LANGUAGES or status not in STATUSES:
        raise ValueError("Invalid language or status")
    source_status=frappe.db.get_value(KNOW,knowledge,"status")
    if source_status not in ("Ready","Ready for Preview"):
        raise ValueError("Knowledge Source must be Ready")
    return {"setup_name":setup_name,"ai_agent":ai_agent,"knowledge_source":knowledge,"language":language,"status":status}

@frappe.whitelist(methods=["GET"])
def capability():
    require_schema()
    agents=frappe.get_all(AGENT,filters={"ai_provider":["!=",""]},fields=["name","agent_name","ai_provider","language"],order_by="modified desc, name asc",limit_page_length=100)
    sources=frappe.get_all(KNOW,filters={"status":["in",["Ready","Ready for Preview"]]},fields=["name","title","language"],order_by="modified desc, name asc",limit_page_length=100)
    return {"agents":[dict(x) for x in agents],"sources":[dict(x) for x in sources]}

@frappe.whitelist(methods=["GET"])
def list_setups():
    require_schema()
    rows=frappe.get_all(DT,fields=FIELDS,order_by="modified desc, name asc",limit_page_length=101)
    return {"rows":[dict(x) for x in rows[:100]],"truncated":len(rows)>100}

@frappe.whitelist(methods=["POST"])
def save_setup(values,name=None,expected_modified=None):
    require_schema()
    try:
        if isinstance(values,str):
            values=json.loads(values)
        values=validate(values)
        if name and not valid_id(name):
            raise ValueError("Invalid Chat Setup ID")
    except (ValueError,TypeError) as exc:
        frappe.throw(str(exc))
    if name:
        doc=frappe.get_doc(DT,name)
        if not expected_modified or str(doc.modified)!=str(expected_modified):
            frappe.throw("Chat Setup changed; reload before editing")
        doc.update(values)
        doc.save(ignore_permissions=True)
    else:
        doc=frappe.get_doc({"doctype":DT,**values})
        doc.insert(ignore_permissions=True)
    return {k:doc.get(k) for k in FIELDS}

@frappe.whitelist(methods=["POST"])
def delete_setup(name,expected_modified=None):
    require_schema()
    if not valid_id(name):
        frappe.throw("Invalid Chat Setup ID")
    doc=frappe.get_doc(DT,name)
    if not expected_modified or str(doc.modified)!=str(expected_modified):
        frappe.throw("Chat Setup changed; reload before deleting")
    frappe.delete_doc(DT,name,ignore_permissions=True)
    return {"deleted":True,"name":name}
