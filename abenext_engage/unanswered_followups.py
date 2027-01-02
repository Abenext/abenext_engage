"""Create the next follow-up when nobody answers. Creating one never starts a call."""
import datetime as dt
import frappe
from abenext_engage.e2_policy import validate_record
from abenext_engage.calling_hours import SETTING as HOURS,hours,zone_for
from abenext_engage.unanswered_policy import OUTCOMES,choice,follow_up_id,next_due

SETTING="abenext_engage_unanswered_followups"
FOLLOW="ABX Engage Follow Up"
CONTACT="ABX Engage Contact"
FIELDS=["status","timezone","mobile_number","reference","modified"]


def plan():
    return choice(frappe.conf.get(SETTING))


def _next(when,contact):
    """Date, time and timezone in the country of the number that was called."""
    from abenext_engage.e2_api import resolved_contact
    zone=zone_for(resolved_contact(contact).get("mobile_number"),contact.timezone)
    return (*next_due(when,zone,dt.datetime.now(dt.timezone.utc),hours(frappe.conf.get(HOURS))),zone)


def _insert(request,values):
    name=follow_up_id(request)
    if frappe.db.exists(FOLLOW,name):return None
    doc=frappe.get_doc({"doctype":FOLLOW,**validate_record("followups",values)})
    doc.insert(ignore_permissions=True,set_name=name)
    return doc


def after_callback(job,request):
    """The approved tries are used up: close that follow-up and plan the next one."""
    when=plan()
    if when=="off":return None
    old=frappe.get_doc(FOLLOW,job.follow_up,for_update=True)
    contact=frappe.db.get_value(CONTACT,old.contact,FIELDS,as_dict=True)
    if old.status!="Pending" or not contact or contact.status!="Active":return None
    if old.commitment and frappe.db.get_value("ABX Engage Commitment",old.commitment,"status")!="Pending":return None
    day,clock,zone=_next(when,contact)
    tries=str(job.attempts)+(" call" if job.attempts==1 else " calls")
    new=_insert(request,{"contact":old.contact,"commitment":old.commitment or "","call_review":old.call_review or "",
        "subject":old.subject,"due_date":day,"due_time":clock,"timezone":zone,
        "notes":"Created automatically: "+tries+" not answered.","status":"Pending"})
    if new:
        old.status="Cancelled"
        old.notes=((old.notes or "")+"\nNot answered after "+tries+". A new follow-up was created.").strip()[-1000:]
        old.save(ignore_permissions=True)
    return new


def after_studio_calls():
    """Calls started by hand in Voice Studio. Each one is looked at once."""
    from abenext_engage.live_call_ledger import Ledger
    from abenext_engage.provider_credentials import private_dir
    ledger=Ledger(private_dir())
    if not ledger.path.exists():return 0
    created=0
    when=plan()
    for row in ledger.finished_contact_calls():
        if when!="off" and row["terminal"] in OUTCOMES:
            contact=frappe.db.get_value(CONTACT,row["contact"],FIELDS,as_dict=True)
            # A follow-up that is already planned for this contact is enough.
            if contact and contact.status=="Active" and not frappe.db.exists(FOLLOW,{"contact":row["contact"],"status":"Pending"}):
                day,clock,zone=_next(when,contact)
                if _insert(row["request"],{"contact":row["contact"],"commitment":"","call_review":"",
                        "subject":"Follow up on our earlier missed call","due_date":day,"due_time":clock,"timezone":zone,
                        "notes":"Created automatically: call not answered ("+OUTCOMES[row["terminal"]].lower()+").","status":"Pending"}):created+=1
        frappe.db.commit()
        ledger.forget_contact_call(row["request"])
    return created


def tick():
    from abenext_engage.execution_api import lock
    try:
        with lock():return after_studio_calls()
    except RuntimeError as exc:
        if str(exc)!="Another E1 operation is active":raise
        return 0
