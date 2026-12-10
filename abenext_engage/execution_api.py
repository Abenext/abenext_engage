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
    rows=frappe.get_all(DT,filters={"mode":MODE},fields=FIELDS,order_by="scheduled_utc asc, name asc",limit_page_length=101)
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
        names=frappe.get_all(DT,filters={"mode":MODE,"state":["in",["Scheduled","Retry scheduled"]],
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
        if doc.mode!=MODE or str(doc.modified)!=str(expected_modified):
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
        if doc.mode!=MODE or str(doc.modified)!=str(expected_modified) or doc.state in TERMINAL:
            frappe.throw("Execution changed or already terminal")
        result=write(doc,{"state":"Cancelled","last_outcome":"Cancelled","reason":"Cancelled by test operator"})
        frappe.db.commit()
        return result


# Live callbacks are separate from the isolated simulation. They never inherit
# permission from a draft rule, a saved contact or the simulation switch.
from abenext_engage.execution_policy import LIVE_MODE,live_job_id,callback_request,callback_approval,callback_result,utc
from abenext_engage.live_phone_policy import valid_number

CALLBACK_FIELDS=FIELDS+["approval_digest","approval_until","approved_route_digest"]

def callbacks_enabled():
    flag=frappe.conf.get("abenext_engage_live_callbacks_enabled")
    return (type(flag) is int and flag==1 and frappe.session.user=="Administrator"
            and "abenext_engage" in frappe.get_installed_apps())

def callback_gate():
    schema()
    if not callbacks_enabled():
        frappe.throw("Live callbacks are not enabled for this site",frappe.PermissionError)

def callback_source(follow_up,rule,*,for_update=False):
    if not valid_id(follow_up) or not valid_id(rule):
        raise ValueError("Invalid callback links")
    row=frappe.db.get_value(FOLLOW,follow_up,[*FOLLOW_FIELDS,"modified"],as_dict=True,for_update=for_update)
    cfg=frappe.db.get_value(RULE_DT,rule,[*RULE_FIELDS,"modified"],as_dict=True,for_update=for_update)
    if not row or not cfg:
        raise ValueError("Callback source unavailable")
    contact=frappe.db.get_value("ABX Engage Contact",row.contact,
                    ["name","status","mobile_number","modified","reference"],as_dict=True,for_update=for_update)
    if not contact:
        raise ValueError("Contact unavailable")
    record=dict(row)
    record.update(name=follow_up,modified=str(row.modified),contact_status=contact.status)
    if row.commitment:
        linked=frappe.db.get_value("ABX Engage Commitment",row.commitment,
                       ["contact","status","modified"],as_dict=True,for_update=for_update)
        if not linked or linked.contact!=row.contact:
            raise ValueError("Commitment contact mismatch")
        record.update(commitment_status=linked.status,commitment_revision=str(linked.modified))
    if row.get("call_review"):
        review=frappe.db.get_value("ABX Engage Call Review",row.call_review,["contact","status","outcome","modified"],as_dict=True,for_update=for_update)
        record["review_eligible"]=bool(review and review.contact==row.contact and review.status=="Reviewed" and review.outcome in ("Follow-up required","Commitment made"))
        record["review_revision"]=str(review.modified) if review else ""
    from abenext_engage.e2_api import resolved_contact
    person=resolved_contact(contact,for_update=for_update);person["modified"]=str(person["modified"])
    return record,{k:cfg[k] for k in RULE_FIELDS},person,str(cfg.modified)

def exact_callback(follow_up,rule,until=None,*,for_update=False):
    from abenext_engage.live_route_source import authorized
    from abenext_engage.live_operator_api import runtime_state
    record,config,contact,rr=callback_source(follow_up,rule,for_update=for_update)
    if not valid_number(contact.get("mobile_number")):
        raise ValueError("Save a valid international mobile number in Contacts.")
    try:
        route=authorized()["route"]
    except Exception:
        raise PermissionError("Live route authorization unavailable. Check Voice Studio and owner approval.") from None
    if route.get("authorization_mode")=="local-owner":
        from abenext_engage.live_renewal import effective_until
        approved_until=effective_until()
    elif route.get("authorization_mode")=="central" and route.get("central_callback_entitled") is True:
        from abenext_engage.execution_policy import central_callback_until
        approved_until=central_callback_until(record,config,route,now())
    else:
        raise PermissionError("Approved callback authorization required")
    until=until or approved_until
    if not approved_until or utc(until)>utc(approved_until):
        raise PermissionError("Existing owner approval window required")
    if utc(until)<=now():
        raise PermissionError("Owner approval expired. Renew live authorization.")
    plan=callback_approval(record,config,contact,route,until,now())
    return record,config,rr,route,plan

# Only explicitly recognized validation messages may reach the browser.
CALLBACK_REASONS={
    "Invalid callback links":"Invalid follow-up or rule. Refresh the list.",
    "Callback source unavailable":"Follow-up or automation rule is missing.",
    "Contact unavailable":"Contact is missing.",
    "Commitment contact mismatch":"Linked commitment belongs to another contact.",
    "Standalone owner authorization required":"Standalone owner authorization is not available.",
    "Approved callback authorization required":"Current signed callback authorization is unavailable.",
    "Commercial callback must fit within the next 24 hours":"Choose a callback within the next 24 hours.",
    "Existing owner approval window required":"Renew the owner approval window.",
    "Owner approval expired. Renew live authorization.":"Owner approval expired. Renew live authorization.",
    "Live route authorization unavailable. Check Voice Studio and owner approval.":"Live route authorization unavailable. Check Voice Studio and owner approval.",
    "Save a valid international mobile number in Contacts.":"Save a valid international mobile number in Contacts.",
    "Contact mobile number must be approved":"Contact mobile does not match the approved destination. Select this contact in Voice Studio and obtain owner acceptance of any changed route.",
    "Enable the saved automatic greeting for scheduled callbacks":"Enable Automatic Greeting in Voice Studio.",
    "Pending active callback required":"Follow-up, contact, commitment or callback rule is not eligible.",
    "Active exact contact required":"Select an active contact.",
    "Call must fit within the existing owner approval window":"Choose a due time within the owner approval window, allowing time for the call.",
    "Reschedule this expired callback before approving":"Due time has passed. Reschedule the follow-up.",
    "A live execution already exists for this follow-up":"A callback already exists. Check Execution Monitor.",
    "Live media service unavailable or version mismatch":"Live media service unavailable or version mismatch. Check Voice Studio.",
}
@frappe.whitelist(methods=["GET"])
def direct_callback_options(kind,name):
    """Resolve an existing follow-up and saved rules without creating or authorizing anything."""
    schema()
    if kind not in ("commitments","followups") or not valid_id(name):
        raise ValueError("Invalid callback source")
    if not callbacks_enabled():
        return {"available":False,"reason":"Live callbacks are disabled for this site."}
    if kind=="commitments":
        source=frappe.db.get_value("ABX Engage Commitment",name,["contact","status"],as_dict=True)
        if not source or source.status!="Pending":
            return {"available":False,"reason":"Commitment is not pending."}
        linked=frappe.get_all(FOLLOW,filters={"commitment":name,"contact":source.contact,"status":"Pending"},
                              fields=["name"],limit_page_length=2)
        if len(linked)!=1:
            return {"available":False,"reason":"Exactly one pending linked follow-up is required. Check linked follow-ups."}
        follow_up=linked[0].name
    else:
        follow_up=name
    if frappe.db.get_value(FOLLOW,follow_up,"status")!="Pending":
        return {"available":False,"reason":"Follow-up is not pending."}
    job=frappe.db.get_value(DT,live_job_id(follow_up),["state","reason","mode"],as_dict=True)
    if job:
        return {"available":False,"reason":("Callback: "+job.state+" — "+(job.reason or "")) if job.mode==LIVE_MODE else "Execution identity already exists."}
    rules=frappe.get_all(RULE_DT,filters={"action_type":"Callback","status":"Draft"},
                         fields=["name","rule_name"],order_by="rule_name asc,name asc",limit_page_length=101)
    if not rules:
        return {"available":False,"reason":"Create a callback rule in Automation first."}
    if len(rules)>100:
        return {"available":False,"reason":"More than 100 callback rules; select a rule in Follow-up Queue."}
    return {"available":True,"follow_up":follow_up,"rules":[{"name":r.name,"label":r.rule_name} for r in rules]}


@frappe.whitelist(methods=["GET"])
def callback_preview(follow_up,rule):
    schema()
    if not callbacks_enabled():
        return {"eligible":False,"reason":"Live callbacks are disabled for this site."}
    try:
        if frappe.db.exists(DT,live_job_id(follow_up)):
            raise ValueError("A live execution already exists for this follow-up")
        record,config,rr,route,plan=exact_callback(follow_up,rule)
        if utc(plan["scheduled_utc"])<now()-dt.timedelta(minutes=5):
            raise ValueError("Reschedule this expired callback before approving")
        from abenext_engage.live_operator_api import runtime_state
        if runtime_state().get("live_enabled") is not True:
            raise PermissionError("Live media service unavailable or version mismatch")
        return {**plan,"eligible":True,"rule_revision":rr}
    except (ValueError,PermissionError) as exc:
        return {"eligible":False,"reason":CALLBACK_REASONS.get(str(exc),"Saved callback configuration is invalid. Check Voice Studio and the follow-up.")}


@frappe.whitelist(methods=["POST"])
def authorize_callback(follow_up,rule,approval_digest,rule_revision,contact_permission=False,charges_confirmed=False,confirmation=None):
    callback_gate()
    from abenext_engage.gemini_setup import protected_post
    if (not protected_post() or confirmation!="AUTHORIZE_SCHEDULED_CALLBACK"
            or contact_permission is not True or charges_confirmed is not True):
        frappe.throw("Explicit recipient permission and charges authorization required",frappe.PermissionError)
    name=live_job_id(follow_up)
    with lock():
        if frappe.db.exists(DT,name):
            raise ValueError("A live execution already exists; review Execution Monitor")
        record,config,rr,route,plan=exact_callback(follow_up,rule,for_update=True)
        if rr!=rule_revision or plan["digest"]!=approval_digest or utc(plan["scheduled_utc"])<now()-dt.timedelta(minutes=5):
            raise ValueError("Callback approval or schedule changed; review again")
        doc=frappe.get_doc({"doctype":DT,"follow_up":follow_up,"rule":rule,
             "action_type":"Callback","scheduled_utc":utc(plan["scheduled_utc"]).isoformat(timespec="microseconds"),
             "state":"Scheduled","attempts":0,"last_outcome":"Not attempted",
             "reason":"Explicit callback approved; waiting for scheduler","rule_revision":rr,
             "follow_revision":record["modified"],"mode":LIVE_MODE,"approval_digest":plan["digest"],
             "approval_until":plan["until"],"approved_route_digest":plan["route_digest"]})
        doc.flags.engage_callback_write=True
        doc.insert(ignore_permissions=True,set_name=name)
        if doc.name!=name:raise RuntimeError("Callback identity mismatch")
        frappe.db.commit()
        return public(doc)

def callback_write(doc,change):
    if doc.mode!=LIVE_MODE:raise PermissionError("Live execution required")
    doc.update(change)
    doc.flags.engage_callback_write=True
    doc.save(ignore_permissions=True)

@frappe.whitelist(methods=["GET"])
def list_callbacks():
    schema()
    rows=frappe.get_all(DT,filters={"mode":LIVE_MODE},fields=FIELDS,
                        order_by="scheduled_utc asc, name asc",limit_page_length=101)
    return {"enabled":callbacks_enabled(),"rows":[public(row) for row in rows[:100]],"truncated":len(rows)>100,"mode":LIVE_MODE}

@frappe.whitelist(methods=["POST"])
def cancel_callback(name,expected_modified):
    schema()
    from abenext_engage.gemini_setup import protected_post
    if not protected_post() or not valid_id(name):raise PermissionError("Protected cancellation required")
    with lock():
        doc=frappe.get_doc(DT,name)
        if doc.mode!=LIVE_MODE or str(doc.modified)!=str(expected_modified) or doc.state not in ("Scheduled","Retry scheduled"):
            raise ValueError("Only an unchanged, not-dispatched callback can be cancelled here")
        callback_write(doc,{"state":"Cancelled","last_outcome":"Cancelled","reason":"Cancelled by operator before dispatch"})
        frappe.db.commit()
        return public(doc)

def check_callback(doc,*,for_update=False):
    record,config,rr,route,plan=exact_callback(doc.follow_up,doc.rule,doc.approval_until,for_update=for_update)
    if (rr!=doc.rule_revision or record["modified"]!=doc.follow_revision or plan["digest"]!=doc.approval_digest
            or route["digest"]!=doc.approved_route_digest):
        raise PermissionError("Approved sources or route changed")
    return record,config,route,plan

def process_callbacks():
    """One paid attempt at most per scheduler tick, only after exact approval.
    No catch-up beyond the disclosed five-minute scheduling tolerance.
    Never automatically resend a claimed/uncertain provider request.
    """
    if not callbacks_enabled():return {"enabled":False}
    callback_gate()
    from abenext_engage.live_control import exchange
    from abenext_engage.live_operator_api import runtime_state
    from abenext_engage.provider_credentials import private_dir
    from abenext_engage.live_call_ledger import Ledger
    ledger=Ledger(private_dir())
    with lock():
        names=frappe.get_all(DT,filters={"mode":LIVE_MODE,"state":"Awaiting outcome"},
                             pluck="name",order_by="modified asc",limit_page_length=50)
        for name in names:
            doc=frappe.get_doc(DT,name)
            result=ledger.callback_observation("out:"+callback_request(doc.name,doc.attempts))
            if result is None:
                callback_write(doc,{"state":"Blocked","last_outcome":"Uncertain","reason":"No confirmed reservation; manual review required; no retry"})
            elif result["state"]=="terminal":
                terminal=result["terminal"]
                if terminal=="completed":
                    callback_write(doc,{"state":"Completed","last_outcome":"Completed","reason":"Carrier call completed; review follow-up before closing task"})
                else:
                    try:
                        _,config,route,_=check_callback(doc,for_update=True)
                        change=callback_result(terminal,doc.attempts,config,now(),doc.approval_until,route["settings"]["max_seconds"])
                    except (ValueError,PermissionError):
                        change={"state":"Blocked","last_outcome":{"busy":"Busy","no-answer":"No answer","failed":"Failed","canceled":"Cancelled"}.get(terminal,"Uncertain"),"reason":"Approval or source unavailable; no retry"}
                    callback_write(doc,change)
            frappe.db.commit()
        names=frappe.get_all(DT,filters={"mode":LIVE_MODE,"state":["in",["Scheduled","Retry scheduled"]],
                              "scheduled_utc":["<=",now().isoformat(timespec="microseconds")]},
                              pluck="name",order_by="scheduled_utc asc, name asc",limit_page_length=50)
        for name in names:
            doc=frappe.get_doc(DT,name)
            try:
                record,config,route,plan=check_callback(doc,for_update=True)
                stamp=now()
                if stamp>utc(doc.scheduled_utc)+dt.timedelta(minutes=5):
                    raise ValueError("Missed callback window")
                if stamp+dt.timedelta(seconds=route["settings"]["max_seconds"]+60)>utc(doc.approval_until):
                    raise ValueError("Approval expires before call can finish")
                if doc.attempts>=plan["max_attempts"]:raise ValueError("Attempt limit reached")
            except (ValueError,PermissionError):
                callback_write(doc,{"state":"Blocked","reason":"Schedule, source or approval no longer eligible"})
                frappe.db.commit()
                continue
            state=runtime_state()
            if not state.get("live_enabled") or not state.get("dispatch_available") or state.get("active"):
                frappe.db.rollback()
                return {"enabled":True,"submitted":False,"reason":"Authorized idle runtime unavailable"}
            attempt=int(doc.attempts)+1
            request=callback_request(doc.name,attempt)
            # Persist claim before network I/O. Crash before/after dispatch is
            # uncertain and never resets this attempt or reuses a new identity.
            callback_write(doc,{"state":"Awaiting outcome","attempts":attempt,"reason":"Durable callback claim; awaiting carrier evidence"})
            frappe.db.commit()
            try:
                if not callbacks_enabled():raise PermissionError("Callback disabled")
                _,_,fresh,current=check_callback(doc,for_update=True)
                if now()>utc(doc.scheduled_utc)+dt.timedelta(minutes=5) or now()+dt.timedelta(seconds=fresh["settings"]["max_seconds"]+60)>utc(doc.approval_until):
                    raise PermissionError("Callback window expired")
                result=exchange(private_dir(),{"action":"scheduled_callback","agent":fresh["agent"],
                    "revision":fresh["revision"],"route_digest":fresh["digest"],"number":current["number"],
                    "purpose":current["subject"],"request":request,
                    "contact_permission":True,"charges_confirmed":True,
                    "confirmation":"AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES"},timeout=40)
                if result.get("submitted") is not True:
                    callback_write(doc,{"reason":"Submission not confirmed; reconcile exact request; no automatic redial"})
                frappe.db.commit()
                return {"enabled":True,"submitted":result.get("submitted") is True}
            except Exception:
                frappe.db.rollback()
                # The durable claim remains even if no result was recorded.
                return {"enabled":True,"submitted":False,"reason":"Submission unconfirmed; no automatic redial"}
        return {"enabled":True,"submitted":False}
