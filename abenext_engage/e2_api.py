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
        if field=="call_log":
            from abenext_engage.proof import test_gate
            test_gate()
            if frappe.db.get_value(target,values[field],"status") not in ("Completed","Failed"):
                raise ValueError("Select terminal isolated call evidence")
        if field in ("commitment", "call_review"):
            linked_contact = frappe.db.get_value(target, values[field], "contact")
            if linked_contact != values.get("contact"):
                raise ValueError("Linked record belongs to a different contact")


def meeting_fields(spec):
    from abenext_engage import meetings
    return meetings.FIELDS if spec["doctype"]==meetings.FOLLOW and meetings.available() else ()


def record_fields(spec):
    # A field that is newer than this site's table is left out until the record type is reloaded.
    return ["name", *(f for f in spec["fields"] if f!="email_id" or frappe.db.has_column(spec["doctype"],f)), *meeting_fields(spec), "modified"]


def connect_customer(reference,*,for_update=False):
    """Same-site exact customer link; no cross-tenant data or name matching."""
    import re
    if not isinstance(reference,str) or not re.fullmatch(r"CONNECT-[a-f0-9]{64}",reference):
        raise ValueError("Invalid Connect reference")
    dt="Abenext Connect Customer"
    if ("abenext_connect" not in frappe.get_installed_apps() or not frappe.db.exists("DocType",dt)
            or not frappe.get_meta(dt).has_field("mobile_number")):
        raise ValueError("Connect contact master unavailable")
    row=frappe.db.get_value(dt,reference[8:],["name","enabled","mobile_number","modified","customer_name"],as_dict=True,for_update=for_update)
    if not row or not row.enabled:
        raise ValueError("Connect customer unavailable")
    from abenext_engage.live_phone_policy import valid_number
    if not valid_number(row.mobile_number):
        raise ValueError("Save the customer mobile in Connect")
    return row


def resolved_contact(row,*,for_update=False):
    if not row:
        raise ValueError("Contact unavailable")
    item=dict(row)
    if str(item.get("reference") or "").startswith("CONNECT-"):
        master=connect_customer(item["reference"],for_update=for_update)
        item["mobile_number"]=master.mobile_number
        item["modified"]=str(item.get("modified") or "")+"|"+str(master.modified)
    return item


def public_row(doc, spec):
    row = {key: doc.get(key) for key in record_fields(spec)}
    if spec["doctype"]=="ABX Engage Contact" and str(row.get("reference") or "").startswith("CONNECT-"):
        try:row["mobile_number"]=resolved_contact(row)["mobile_number"]
        except ValueError:row["mobile_number"]=""
    if row.get("due_time") is not None:
        row["due_time"] = normalize_time(row["due_time"])
    return row


@frappe.whitelist(methods=["GET"])
def list_records(kind):
    require_admin()
    spec = spec_for(kind)
    rows = frappe.get_all(spec["doctype"], fields=record_fields(spec),
                          order_by="modified desc, name asc", limit_page_length=101)
    result=[public_row(row,spec) for row in rows[:100]]
    if kind=="followups":
        # Display legacy review links without rewriting approved follow-up revisions.
        for row in result:
            if row.get("commitment") and not row.get("call_review"):
                row["call_review"]=frappe.db.get_value("ABX Engage Commitment",row["commitment"],"call_review") or ""
    if result and kind in ("commitments","followups") and frappe.db.exists("DocType","ABX Engage Execution"):
        from abenext_engage.execution_policy import LIVE_MODE,live_job_id
        if kind=="followups":
            linked={row["name"]:[row["name"]] for row in result}
        else:
            linked={}
            # Only the exact single pending follow-up is eligible for the direct action.
            records=frappe.get_all("ABX Engage Follow Up",
                filters={"commitment":["in",[row["name"] for row in result]],"status":"Pending"},
                fields=["name","commitment"],limit_page_length=1001)
            for item in records:
                linked.setdefault(item.commitment,[]).append(item.name)
            if len(records)>1000:
                linked={}
        names={key:live_job_id(ids[0]) for key,ids in linked.items() if len(ids)==1}
        jobs=frappe.get_all("ABX Engage Execution",filters={"mode":LIVE_MODE,"name":["in",list(names.values())]},
            fields=["name","state","reason","modified"],limit_page_length=100) if names else []
        by_id={job.name:job for job in jobs}
        for row in result:
            job=by_id.get(names.get(row["name"]))
            if job:
                row["callback_state"]=job.state
                row["callback_reason"]=job.reason
                if job.state in ("Scheduled","Retry scheduled"):row["callback_job"],row["callback_modified"]=job.name,str(job.modified)
        if kind=="followups":
            from abenext_engage.auto_callbacks import explain
            explain(result)
            from abenext_engage.meetings import explain as explain_meetings
            explain_meetings(result)
    return {"rows":result,"truncated":len(rows)>100}


@frappe.whitelist(methods=["GET"])
def link_options(kind):
    require_admin()
    spec = spec_for(kind)
    from zoneinfo import available_timezones
    result = {"timezones":{"rows":[{"name":z,"label":z.replace("_"," ")} for z in sorted(available_timezones()|{"UTC"}) if not z.startswith(("posix/","right/"))],"truncated":False}}
    if kind=="contacts":
        result["connect_customers"]={"rows":[],"truncated":False}
        dt="Abenext Connect Customer"
        if "abenext_connect" in frappe.get_installed_apps() and frappe.db.exists("DocType",dt) and frappe.get_meta(dt).has_field("mobile_number"):
            from abenext_engage.live_phone_policy import valid_number
            rows=frappe.get_all(dt,filters={"enabled":1},fields=["name","customer_name","mobile_number"],order_by="customer_name asc,name asc",limit_page_length=101)
            result["connect_customers"]={"rows":[{"name":"CONNECT-"+r.name,"label":r.customer_name,"number":r.mobile_number} for r in rows[:100] if valid_number(r.mobile_number)],"truncated":len(rows)>100}
    # Existing site-approved destinations are available in the contact editor.
    # This is a read-only projection, not a change to the phone policy or approval.
    if kind=="contacts" or "contact" in spec["fields"]:
        result["outgoing_numbers"]={"available":False,"rows":[],"truncated":False}
        try:
            from abenext_engage.live_phone_api import load
            from abenext_engage.live_phone_policy import permits
            saved=load()
            if saved:
                settings=saved["settings"]
                numbers=[n for n in settings["allowed_numbers"]
                         if settings["outgoing_mode"]=="approved" and permits(settings,"outgoing",n)]
                result["outgoing_numbers"]={"available":True,
                    "rows":[{"name":n,"label":n} for n in numbers],"truncated":False}
        except Exception:
            pass
    for key, field in spec["fields"].items():
        if field["kind"] != "Link" or (kind=="followups" and key=="commitment"):
            continue
        target = field["options"]
        if not frappe.db.exists("DocType", target):
            frappe.throw("Linked schema unavailable")
        if target=="ABX Engage Call Log":
            from abenext_engage.proof import test_gate
            try:
                test_gate()
            except RuntimeError:
                result[key]={"rows":[],"truncated":False}
                continue
            rows=frappe.get_all(target,filters={"status":["in",["Completed","Failed"]]},fields=["name","status","creation"],order_by="creation desc, name asc",limit_page_length=101)
            result[key]={"rows":[{"name":r.name,"label":str(r.creation)+" · "+r.status} for r in rows[:100]],"truncated":len(rows)>100}
            continue
        label = {"ABX Engage Contact":"contact_name","ABX Engage Agent":"agent_name",
                 "ABX Engage Call Review":"review_title","ABX Engage Commitment":"subject"}[target]
        extra=["timezone"] if target=="ABX Engage Contact" else []
        rows = frappe.get_all(target, fields=["name",label,*extra], order_by="modified desc, name asc", limit_page_length=101)
        result[key] = {"rows":[{"name":r.name,"label":r.get(label),**{k:r.get(k) for k in extra}} for r in rows[:100]],"truncated":len(rows)>100}
    return result


def same_already(kind,clean,name=None):
    """One sentence when this contact or follow-up exists already: two of them would mean two calls."""
    other={"name":["!=",name or ""]}
    if kind=="contacts" and clean.get("mobile_number") and not clean["reference"].startswith("CONNECT-"):
        if name and frappe.db.get_value("ABX Engage Contact",name,"mobile_number")==clean["mobile_number"]:return ""
        found=frappe.db.get_value("ABX Engage Contact",{"mobile_number":clean["mobile_number"],**other},"contact_name")
        if found:return "This number is already saved for "+str(found)+". Open that contact instead."
    if kind=="followups" and clean["status"]=="Pending":
        pending=frappe.get_all("ABX Engage Follow Up",filters={"contact":clean["contact"],"status":"Pending",**other},fields=["name","subject","due_date","due_time"],limit_page_length=100)
        # One whose call was made, cancelled or stopped does not ring again, so a new one is no repetition.
        from abenext_engage.execution_policy import live_job_id
        over=set(frappe.get_all("ABX Engage Execution",filters={"name":["in",[live_job_id(r.name) for r in pending]],"state":["in",["Completed","Cancelled","Blocked"]]},pluck="name")) if pending else set()
        pending=[r for r in pending if live_job_id(r.name) not in over]
        same=lambda row:str(row.subject).strip().lower()==clean["subject"].strip().lower()
        for row in pending:
            if same(row):return "This contact already has a pending follow-up with this subject, for "+frappe.utils.formatdate(row.due_date,"d MMM yyyy")+". Change that one instead."
            if str(row.due_date)==str(clean["due_date"]) and str(frappe.utils.get_time(row.due_time))[:5]==str(frappe.utils.get_time(clean["due_time"]))[:5]:
                return "This contact already has a pending follow-up at this time: "+str(row.subject)+"."
    return ""


def called_again(old,clean):
    """A follow-up that already has a call gets a new time: one call belongs to one follow-up,
    so this one is closed and a new one takes its place. Returns None when nothing has to move."""
    from abenext_engage.execution_policy import live_job_id,new_time
    if old.status!="Pending" or clean["status"]!="Pending":return None
    if not frappe.db.exists("DocType","ABX Engage Execution") or not frappe.db.exists("ABX Engage Execution",live_job_id(old.name)):return None
    from abenext_engage.execution_api import callback_write,lock
    clock=lambda day,time:(str(day),str(frappe.utils.get_time(time))[:5])
    changed=clock(old.due_date,old.due_time)!=clock(clean["due_date"],clean["due_time"]) or old.timezone!=clean["timezone"]
    try:
        with lock():
            job=frappe.get_doc("ABX Engage Execution",live_job_id(old.name),for_update=True)
            step=new_time(job.state,changed)
            if step=="keep":return None
            if step=="wait":raise RuntimeError("Call in progress")
            if job.state in ("Scheduled","Retry scheduled"):
                callback_write(job,{"state":"Cancelled","last_outcome":"Cancelled","reason":"Changed: see the new follow-up."})
            old.status="Cancelled"
            old.notes=((old.notes or "")+"\nChanged: see the new follow-up.").strip()[-1000:]
            old.save(ignore_permissions=True)
            new=frappe.get_doc({"doctype":old.doctype,**clean});new.insert(ignore_permissions=True)
            frappe.db.commit()
            return new
    except RuntimeError as exc:
        if str(exc) not in ("Call in progress","Another E1 operation is active"):raise
        frappe.throw("A call is being made or checked right now. Try again in two minutes.")


@frappe.whitelist(methods=["POST"])
def save_record(kind, values, name=None, expected_modified=None):
    require_admin()
    spec = spec_for(kind)
    try:
        if isinstance(values, str):
            values = json.loads(values)
        if kind=="contacts" and name and valid_id(name) and isinstance(values,dict) and "mobile_number" not in values:
            values={**values,"mobile_number":frappe.db.get_value(spec["doctype"],name,"mobile_number") or ""}
        if kind=="contacts" and name and valid_id(name) and isinstance(values,dict) and "email_id" not in values and "email_id" in record_fields(spec):
            values={**values,"email_id":frappe.db.get_value(spec["doctype"],name,"email_id") or ""}
        if kind=="followups" and name and valid_id(name) and isinstance(values,dict):
            # The unified editor no longer exposes the legacy commitment link.
            # Keep existing references even when an older/newer client omits it.
            legacy=frappe.db.get_value(spec["doctype"],name,"commitment") or ""
            if "commitment" in values and (values["commitment"] or "")!=legacy:
                raise ValueError("Existing commitment link cannot be changed")
            values={**values,"commitment":legacy}
            if "call_review" not in values:
                values["call_review"]=frappe.db.get_value(spec["doctype"],name,"call_review") or ""
        clean = validate_record(kind, values)
        if kind=="contacts" and clean["reference"].startswith("CONNECT-"):
            # Lock the exact Connect identity until the contact transaction finishes.
            master=connect_customer(clean["reference"],for_update=True)
            if name and frappe.db.get_value(spec["doctype"],name,"reference") not in (clean["reference"],):
                raise ValueError("Create a new linked contact instead of changing contact identity")
            if frappe.db.exists(spec["doctype"],{"reference":clean["reference"],"name":["!=",name or ""]}):
                raise ValueError("Connect customer already linked")
            clean["contact_name"]=str(master.customer_name)[:100]
        if kind=="contacts" and name:
            old=frappe.db.get_value(spec["doctype"],name,"reference")
            if str(old or "").startswith("CONNECT-") and old!=clean["reference"]:
                raise ValueError("Linked contact identity cannot change")
        validate_links(kind, clean)
        if name and not valid_id(name):
            raise ValueError("Invalid record ID")
    except (ValueError, TypeError) as exc:
        frappe.throw(str(exc))
    twice=same_already(kind,clean,name)
    if twice:return {"duplicate":twice}
    if name:
        doc = frappe.get_doc(spec["doctype"], name)
        if not expected_modified or str(doc.modified) != str(expected_modified):
            frappe.throw("Record changed; reload before editing")
        moved=called_again(doc,clean) if kind=="followups" else None
        if moved:return public_row(moved,spec)
        if kind=="followups" and doc.get("meeting_state")=="Confirmed" and (str(doc.due_date),normalize_time(doc.due_time),doc.timezone)!=(clean["due_date"],clean["due_time"],clean["timezone"]):
            doc.meeting_state="Requested" # the client knows only the old time
        doc.update(clean)
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.get_doc({"doctype":spec["doctype"], **clean})
        doc.insert(ignore_permissions=True)
    if kind=="commitments" and auto_followups_enabled():
        _auto_followup(doc.name)
    return public_row(doc, spec)

def auto_followups_enabled():
    flag=frappe.conf.get("abenext_engage_auto_followups")
    return (type(flag) is int and flag==1 and frappe.session.user=="Administrator"
            and "abenext_engage" in frappe.get_installed_apps())

def _auto_followup(name):
    """Private same-transaction helper; source row lock serializes with manual creation."""
    from abenext_engage.e2_policy import automatic_followup_values
    if not auto_followups_enabled() or not valid_id(name):
        return False
    source=spec_for("commitments")
    target=spec_for("followups")
    row=frappe.db.get_value(source["doctype"],name,record_fields(source),as_dict=True,for_update=True)
    if not row or row.status!="Pending":
        return False
    # A cancelled/completed task is a deliberate decision. Never recreate it automatically.
    if frappe.db.get_value(target["doctype"],{"commitment":name},"name",for_update=True):
        return False
    contact_status=frappe.db.get_value("ABX Engage Contact",row.contact,"status")
    review=None
    if row.call_review:
        review=frappe.db.get_value("ABX Engage Call Review",row.call_review,
                                   ["contact","status","outcome"],as_dict=True)
        if not review or review.contact!=row.contact:
            return False
    values=automatic_followup_values(row,contact_status,review.status if review else None,
                                    review.outcome if review else None)
    if values is None:
        return False
    validate_links("followups",values)
    frappe.get_doc({"doctype":target["doctype"],**values}).insert(ignore_permissions=True)
    return True

def auto_followups_tick():
    """Backfill existing eligible commitments in bounded batches; no carrier actions."""
    if not auto_followups_enabled():
        return {"enabled":False,"created":0}
    require_admin()
    spec_for("commitments")
    spec_for("followups")
    # Filter already-linked and ineligible sources before applying the batch limit.
    names=frappe.db.sql("""
        SELECT c.name FROM `tabABX Engage Commitment` c
        JOIN `tabABX Engage Contact` p ON p.name=c.contact AND p.status='Active'
        LEFT JOIN `tabABX Engage Call Review` r ON r.name=c.call_review AND r.contact=c.contact
        WHERE c.status='Pending'
          AND (COALESCE(c.call_review,'')='' OR (r.status='Reviewed' AND r.outcome IN ('Follow-up required','Commitment made')))
          AND NOT EXISTS (SELECT 1 FROM `tabABX Engage Follow Up` f WHERE f.commitment=c.name)
        ORDER BY c.due_date,c.due_time,c.name LIMIT 50
    """,pluck=True)
    created=0
    for name in names:
        if _auto_followup(name):
            created+=1
    return {"enabled":True,"created":created,"external_dispatches":0}

@frappe.whitelist(methods=["POST"])
def followup_from_commitment(kind,name,expected_modified,confirmation=None):
    """Create an internal draft follow-up using the existing commitment and review links."""
    require_admin()
    from abenext_engage.gemini_setup import protected_post
    from abenext_engage.provider_credentials import private_dir
    from abenext_engage.e1_policy import attempt_lock
    if kind!="commitments" or not valid_id(name) or confirmation!="CREATE_INTERNAL_FOLLOWUP" or not protected_post():
        frappe.throw("Explicit follow-up authorization required",frappe.PermissionError)
    source=spec_for("commitments")
    target=spec_for("followups")
    with attempt_lock(private_dir()):
        row=frappe.db.get_value(source["doctype"],name,record_fields(source),as_dict=True,for_update=True)
        if not row or str(row.modified)!=str(expected_modified) or row.status!="Pending":
            frappe.throw("Commitment changed or not pending")
        existing=frappe.get_all(target["doctype"],filters={"commitment":name,"status":["!=","Cancelled"]},fields=["name"],limit_page_length=2)
        if existing:
            return {"created":False,"reason":"A linked follow-up already exists","name":existing[0].name}
        values=validate_record("followups",{"contact":row.contact,"commitment":name,"subject":row.subject,"due_date":row.due_date,"due_time":row.due_time,"timezone":row.timezone,"notes":"Created from saved commitment; internal follow-up only.","status":"Pending"})
        validate_links("followups",values)
        doc=frappe.get_doc({"doctype":target["doctype"],**values}).insert(ignore_permissions=True)
        frappe.db.commit()
        return {"created":True,"name":doc.name,"external_dispatches":0}


def merge_legacy_followups(apply=False):
    """Explicit Administrator migration. Never delete sources or rewrite existing follow-ups."""
    require_admin()
    if type(apply) is not bool:
        raise ValueError("apply must be a boolean")
    source=spec_for("commitments")
    target=spec_for("followups")
    names=frappe.db.sql("""
        SELECT c.name FROM `tabABX Engage Commitment` c
        WHERE NOT EXISTS (SELECT 1 FROM `tabABX Engage Follow Up` f WHERE f.commitment=c.name)
        ORDER BY c.name
    """,pluck=True)
    result={"apply":apply,"unlinked":len(names),"created":0,"skipped":0,"external_dispatches":0}
    if not apply:
        return result
    for name in names:
        try:
            row=frappe.db.get_value(source["doctype"],name,record_fields(source),as_dict=True,for_update=True)
            if not row or frappe.db.get_value(target["doctype"],{"commitment":name},"name",for_update=True):
                result["skipped"]+=1
                continue
            values=validate_record("followups",{"contact":row.contact,"commitment":name,
                "call_review":row.call_review or "","subject":row.subject,"due_date":row.due_date,
                "due_time":row.due_time,"timezone":row.timezone,
                "notes":"Preserved from legacy commitment.",
                "status":{"Pending":"Pending","Fulfilled":"Completed","Cancelled":"Cancelled"}[row.status]})
            validate_links("followups",values)
            frappe.get_doc({"doctype":target["doctype"],**values}).insert(ignore_permissions=True)
            result["created"]+=1
        except BaseException:
            frappe.db.rollback()
            raise
    frappe.db.commit()
    return result
