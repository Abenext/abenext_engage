"""Follow-up calls the owner approved in advance, and why a follow-up is not called.

Standing approval is off until the owner ticks it in Voice Studio. Every other
check (licence, signed route, number policy, working hours, one call at a time)
stays in execution_api. Nothing here dials.
"""
import datetime as dt
import frappe
from abenext_engage.auto_callback_policy import ROUNDS,must_ask,outlook,slot

SETTING="abenext_engage_auto_approve_followups"


def enabled():
    from abenext_engage.execution_api import callbacks_enabled
    flag=frappe.conf.get(SETTING)
    return type(flag) is int and flag==1 and callbacks_enabled()


def rule():
    """The first active callback rule; the owner's choice in the queue still wins for hand approval."""
    from abenext_engage.execution_api import RULE_DT
    found=frappe.get_all(RULE_DT,filters={"action_type":"Callback","status":"Draft"},pluck="name",order_by="creation asc, name asc",limit_page_length=1)
    return found[0] if found else None


def unanswered(contact):
    """Approved follow-ups in a row that this person did not answer."""
    from abenext_engage.execution_api import DT,FOLLOW
    from abenext_engage.execution_policy import LIVE_MODE
    ids=frappe.get_all(FOLLOW,filters={"contact":contact},pluck="name",order_by="creation desc",limit_page_length=50)
    if not ids:return False
    outcomes=frappe.get_all(DT,filters={"mode":LIVE_MODE,"follow_up":["in",ids],"last_outcome":["!=","Not attempted"]},
                            pluck="last_outcome",order_by="modified desc",limit_page_length=ROUNDS)
    return must_ask(outcomes)


def call_time(name,rule_name):
    """When this follow-up would ring, in working hours of the country called."""
    from abenext_engage.execution_api import callback_source,calling_for,now
    from abenext_engage.execution_policy import first_call,utc
    from abenext_engage.e3_policy import preview
    from abenext_engage.live_phone_policy import valid_number
    record,config,contact,_=callback_source(name,rule_name)
    if not valid_number(contact.get("mobile_number")):raise ValueError("Save a valid international mobile number in Contacts.")
    plan=preview(record,config,now())
    if plan["state"] not in ("Due","Scheduled"):raise ValueError("Pending active callback required")
    calling=calling_for(contact)
    moved=first_call(plan,calling)
    return {"planned":utc(plan["scheduled_utc"]),"call":utc(moved["scheduled_utc"]),"local":moved["scheduled_local"],
            "calling":calling,"contact":record["contact"]}


def pending():
    from abenext_engage.execution_api import DT,FOLLOW
    from abenext_engage.execution_policy import live_job_id
    today=dt.datetime.now(dt.timezone.utc).date()
    rows=frappe.get_all(FOLLOW,filters={"status":"Pending","due_date":["between",[today-dt.timedelta(days=5),today+dt.timedelta(days=1)]]},
                        pluck="name",order_by="due_date asc, due_time asc, name asc",limit_page_length=200)
    return [name for name in rows if not frappe.db.exists(DT,live_job_id(name))]


def approve_due():
    """Approve at most one follow-up whose time has come. process_callbacks then calls it."""
    if not enabled():return {"enabled":False}
    from abenext_engage.execution_api import FOLLOW,lock,now,schedule
    from abenext_engage.live_operator_api import runtime_state
    from abenext_engage.calling_hours import is_open
    chosen=rule()
    if not chosen:return {"enabled":True,"approved":0}
    state=runtime_state()
    if not state.get("live_enabled") or not state.get("dispatch_available") or state.get("active"):
        return {"enabled":True,"approved":0}
    with lock():
        for name in pending():
            try:
                plan=call_time(name,chosen)
                stamp=now()
                when=slot(plan["call"],stamp,is_open(stamp,*plan["calling"]))
                if when=="wait" or when=="missed" or unanswered(plan["contact"]):continue
                if when=="late":
                    # Another call was in progress, or calling was just turned on.
                    from zoneinfo import ZoneInfo
                    doc=frappe.get_doc(FOLLOW,name,for_update=True)
                    local=stamp.astimezone(ZoneInfo(doc.timezone))
                    doc.due_date,doc.due_time=local.date().isoformat(),local.strftime("%H:%M:00")
                    doc.save(ignore_permissions=True)
                schedule(name,chosen)
                frappe.db.commit()
                return {"enabled":True,"approved":1}
            except (ValueError,PermissionError):
                frappe.db.rollback()
    return {"enabled":True,"approved":0}


def explain(rows):
    """Add one plain sentence to every pending follow-up without a call job."""
    from abenext_engage.execution_api import CALLBACK_REASONS,callbacks_enabled,now
    from abenext_engage.live_operator_api import runtime_state
    open_rows=[row for row in rows if row.get("status")=="Pending" and not row.get("callback_state")]
    if not open_rows:return
    allowed=callbacks_enabled()
    live=allowed and runtime_state().get("live_enabled") is True
    from abenext_engage.calling_hours import is_open
    chosen,auto=rule(),enabled()
    for row in open_rows:
        plan=problem=None
        if chosen:
            try:plan=call_time(row["name"],chosen)
            except (ValueError,PermissionError) as exc:problem=CALLBACK_REASONS.get(str(exc),"This follow-up cannot be called. Check its contact and time.")
        row["call_auto"]=auto
        row.update(outlook(plan,now(),allowed=allowed,live=live,rule=bool(chosen),auto=auto,
                           ask=bool(auto and plan and unanswered(plan["contact"])),problem=problem,
                           open_now=bool(plan and is_open(now(),*plan["calling"]))))
