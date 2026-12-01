"""Administrator simulation queue. No carrier access and no customer dispatch."""
import datetime as dt
import frappe
from abenext_engage.e3_api import require_schema,context_record,FOLLOW,FOLLOW_FIELDS,DT as RULE_DT,RULE_FIELDS
from abenext_engage.execution_policy import MODE,allowed,job_id,evaluate,outcome_transition,TERMINAL
from abenext_engage.e3_policy import preview
from abenext_engage.agent_policy import valid_id
from abenext_engage.e1_policy import attempt_lock
from pathlib import Path

DT="ABX Engage Execution"
FIELDS=["name","follow_up","rule","action_type","scheduled_utc","state","attempts","last_outcome","reason","rule_revision","follow_revision","mode","modified"]


def enabled():
    return allowed(frappe.local.site,frappe.get_installed_apps(),frappe.session.user,
                   frappe.conf.get("abenext_engage_execution_test"),frappe.conf.get("abenext_engage_e1_test"))


def schema():
    require_schema()
    if not frappe.db.exists("DocType",DT):
        frappe.throw("Execution schema unavailable; complete targeted upgrade")


def gate():
    schema()
    if not enabled():
        frappe.throw("Execution simulation is restricted to explicitly enabled isolated test sites",frappe.PermissionError)


def lock():
    private=Path(frappe.get_site_path("private"))
    if not private.is_dir() or private.is_symlink():
        raise RuntimeError("Protected private directory required")
    return attempt_lock(private.resolve())


def now():
    return dt.datetime.now(dt.timezone.utc)


def source(follow_up,rule):
    if not valid_id(follow_up) or not valid_id(rule):
        raise ValueError("Invalid source ID")
    row=frappe.db.get_value(FOLLOW,follow_up,[*FOLLOW_FIELDS,"modified"],as_dict=True)
    config=frappe.db.get_value(RULE_DT,rule,[*RULE_FIELDS,"modified"],as_dict=True)
    if not row or not config:
        raise ValueError("Source unavailable")
    return context_record(row),{k:config[k] for k in RULE_FIELDS},str(config.modified),str(row.modified)


def public(doc):
    return {key:doc.get(key) for key in FIELDS}


def write(doc,change):
    if change:
        doc.update(change)
        doc.flags.engage_simulation_write=True
        doc.save(ignore_permissions=True)
    return public(doc)


@frappe.whitelist(methods=["GET"])
def list_jobs():
    schema()
    if not enabled():
        return {"enabled":False,"rows":[],"truncated":False,"mode":MODE}
    rows=frappe.get_all(DT,fields=FIELDS,order_by="scheduled_utc asc, name asc",limit_page_length=101)
    return {"enabled":True,"rows":[public(row) for row in rows[:100]],"truncated":len(rows)>100,"mode":MODE}


@frappe.whitelist(methods=["POST"])
def enqueue(follow_up,rule):
    gate()
    name=job_id(follow_up,rule)
    with lock():
        if frappe.db.exists(DT,name):
            return public(frappe.get_doc(DT,name))
        record,config,rr,fr=source(follow_up,rule)
        plan=preview(record,config,now())
        if plan["state"] not in ("Due","Scheduled"):
            frappe.throw("Follow-up is not eligible")
        doc=frappe.get_doc({"doctype":DT,"follow_up":follow_up,"rule":rule,
                            "action_type":config["action_type"],"scheduled_utc":dt.datetime.fromisoformat(plan["scheduled_utc"]).isoformat(timespec="microseconds"),
                            "state":"Scheduled","attempts":0,"last_outcome":"Not attempted",
                            "reason":"Scheduled internal simulation","rule_revision":rr,"follow_revision":fr,"mode":MODE})
        doc.flags.engage_simulation_write=True
        doc.insert(ignore_permissions=True,set_name=name)
        if doc.name!=name:
            raise RuntimeError("Execution identity mismatch")
        frappe.db.commit()
        return public(doc)


def process_due():
    """One bounded batch, simulation only. Scheduler wrapper calls this as Administrator."""
    gate()
    with lock():
        stamp=now()
        names=frappe.get_all(DT,filters={"state":["in",["Scheduled","Retry scheduled"]],
                                        "scheduled_utc":["<=",stamp.isoformat(timespec="microseconds")]},
                             pluck="name",order_by="scheduled_utc asc, name asc",limit_page_length=50)
        changed=0
        for name in names:
            doc=frappe.get_doc(DT,name)
            try:
                record,config,rr,fr=source(doc.follow_up,doc.rule)
                change=evaluate(record,config,public(doc),stamp,rr,fr)
            except (ValueError,TypeError,KeyError,OverflowError):
                change={"state":"Blocked","reason":"Invalid or missing source; review required"}
            if change:
                write(doc,change)
                changed+=1
        frappe.db.commit()
        return {"processed":changed,"examined":len(names),"mode":MODE,"external_dispatches":0}


@frappe.whitelist(methods=["POST"])
def run_due():
    return process_due()


@frappe.whitelist(methods=["POST"])
def record_outcome(name,outcome,expected_modified):
    gate()
    if not valid_id(name):
        frappe.throw("Invalid execution ID")
    with lock():
        doc=frappe.get_doc(DT,name)
        if str(doc.modified)!=str(expected_modified):
            frappe.throw("Execution changed; reload")
        record,config,rr,fr=source(doc.follow_up,doc.rule)
        change=outcome_transition(record,config,public(doc),now(),outcome,rr,fr)
        result=write(doc,change)
        frappe.db.commit()
        return result


@frappe.whitelist(methods=["POST"])
def cancel(name,expected_modified):
    gate()
    if not valid_id(name):
        frappe.throw("Invalid execution ID")
    with lock():
        doc=frappe.get_doc(DT,name)
        if str(doc.modified)!=str(expected_modified) or doc.state in TERMINAL:
            frappe.throw("Execution changed or already terminal")
        result=write(doc,{"state":"Cancelled","last_outcome":"Cancelled","reason":"Cancelled by test operator"})
        frappe.db.commit()
        return result
