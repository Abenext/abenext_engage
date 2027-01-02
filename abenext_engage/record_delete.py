"""Delete one record from a list page. Only the Administrator, only after a confirmation.
Frappe keeps its own copy under Deleted Document, so a mistake can be undone in Desk."""
import re
import frappe
from abenext_engage.agent_policy import valid_id

JOB="ABX Engage Execution"
FOLLOW="ABX Engage Follow Up"
KINDS={"contacts":"ABX Engage Contact","followups":FOLLOW,"reviews":"ABX Engage Call Review","commitments":"ABX Engage Commitment",
       "rules":"ABX Engage Automation Rule","knowledge":"ABX Engage Knowledge","chat":"ABX Engage Conversation"}
VISITOR=re.compile(r"WEB-[0-9a-f]{32}( .*)?")
BUSY="A call is being made or checked right now. Try again in two minutes."


class Refused(Exception):
    """A plain sentence for the owner."""


def _drop(doctype,name):
    frappe.delete_doc(doctype,name,ignore_permissions=True,force=True)


def _jobs(filters):
    return frappe.get_all(JOB,filters=filters,fields=["name","state"],limit_page_length=0) if frappe.db.exists("DocType",JOB) else []


def _followup(name):
    jobs=_jobs({"follow_up":name})
    if any(job.state=="Awaiting outcome" for job in jobs):raise Refused(BUSY)
    for job in jobs:_drop(JOB,job.name)
    commitment=frappe.db.get_value(FOLLOW,name,"commitment")
    # A pending commitment without a follow-up would get a new one by itself.
    if commitment and frappe.db.get_value(KINDS["commitments"],commitment,"status")=="Pending":
        frappe.db.set_value(KINDS["commitments"],commitment,"status","Cancelled")
    _drop(FOLLOW,name)


def _all(kind,field,value):
    return frappe.get_all(KINDS[kind],filters={field:value},pluck="name",limit_page_length=0)


def _contact(name):
    for row in _all("followups","contact",name):_followup(row)
    for kind in ("commitments","reviews"):
        for row in _all(kind,"contact",name):_drop(KINDS[kind],row)
    _drop(KINDS["contacts"],name)


def _used_by_followup(kind,field):
    def run(name):
        others=_all("followups",field,name)+(_all("commitments",field,name) if kind=="reviews" else [])
        if others:raise Refused("A follow-up uses this record. Delete that follow-up first.")
        _drop(KINDS[kind],name)
    return run


def _rule(name):
    if any(job.state in ("Scheduled","Retry scheduled","Awaiting outcome") for job in _jobs({"rule":name})):
        raise Refused("A planned call uses this rule. Cancel that call in Follow-ups first.")
    _drop(KINDS["rules"],name)


def _knowledge(name):
    _drop(KINDS["knowledge"],name)


def _chat(name):
    # One line on the page is one visitor: all messages go together.
    label=str(frappe.db.get_value(KINDS["chat"],name,"session_label") or "")
    for row in (_all("chat","session_label",label) if VISITOR.fullmatch(label) else [name]):_drop(KINDS["chat"],row)


RUN={"contacts":_contact,"followups":_followup,"reviews":_used_by_followup("reviews","call_review"),
     "commitments":_used_by_followup("commitments","commitment"),"rules":_rule,"knowledge":_knowledge,"chat":_chat}


@frappe.whitelist(methods=["POST"])
def delete(kind,name,expected_modified=None,confirmation=None):
    from abenext_engage.e2_api import require_admin
    from abenext_engage.execution_api import lock
    require_admin()
    if not isinstance(kind,str) or kind not in RUN or not valid_id(name) or confirmation!="DELETE_RECORD":
        frappe.throw("Explicit deletion confirmation required")
    try:
        with lock():
            modified=frappe.db.get_value(KINDS[kind],name,"modified",for_update=True)
            if not modified:return {"deleted":False,"reason":"This record no longer exists. Reload the page."}
            # Chats never change after they are saved.
            if kind!="chat" and str(modified)!=str(expected_modified):
                return {"deleted":False,"reason":"This record was changed. Reload the page and try again."}
            RUN[kind](name)
            frappe.db.commit()
    except Refused as exc:
        frappe.db.rollback()
        return {"deleted":False,"reason":str(exc)}
    except RuntimeError as exc:
        frappe.db.rollback()
        if str(exc)!="Another E1 operation is active":raise
        return {"deleted":False,"reason":BUSY}
    return {"deleted":True}
