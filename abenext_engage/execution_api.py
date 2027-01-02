"""Approved callbacks: preview, authorise, list, cancel and dispatch."""
import datetime as dt
import frappe
from abenext_engage.e3_api import require_schema,context_record,FOLLOW,FOLLOW_FIELDS,DT as RULE_DT,RULE_FIELDS
from abenext_engage.agent_policy import valid_id
from abenext_engage.e1_policy import attempt_lock
from pathlib import Path

DT="ABX Engage Execution"
FIELDS=["name","follow_up","rule","action_type","scheduled_utc","state","attempts","last_outcome","reason","rule_revision","follow_revision","mode","modified"]


def schema():
    require_schema()
    if not frappe.db.exists("DocType",DT):
        frappe.throw("Execution schema unavailable; complete targeted upgrade")


def lock():
    private=Path(frappe.get_site_path("private"))
    if not private.is_dir() or private.is_symlink():
        raise RuntimeError("Protected private directory required")
    return attempt_lock(private.resolve())


def now():
    return dt.datetime.now(dt.timezone.utc)


def public(doc):
    return {key:doc.get(key) for key in FIELDS}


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
    from abenext_engage.meetings import is_meeting
    if is_meeting(follow_up):raise ValueError("A meeting is not called by the AI")
    row=frappe.db.get_value(FOLLOW,follow_up,[*FOLLOW_FIELDS,"modified"],as_dict=True,for_update=for_update)
    cfg=frappe.db.get_value(RULE_DT,rule,[*RULE_FIELDS,"modified"],as_dict=True,for_update=for_update)
    if not row or not cfg:
        raise ValueError("Callback source unavailable")
    contact=frappe.db.get_value("ABX Engage Contact",row.contact,
                    ["name","status","mobile_number","modified","reference","timezone"],as_dict=True,for_update=for_update)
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

def calling_for(contact):
    """Timezone and working hours for this contact's country."""
    from abenext_engage.calling_hours import SETTING,hours,zone_for
    return zone_for(contact.get("mobile_number"),contact.get("timezone")),hours(frappe.conf.get(SETTING))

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
        approved_until=central_callback_until(record,config,route,now(),calling_for(contact))
    else:
        raise PermissionError("Approved callback authorization required")
    until=until or approved_until
    if not approved_until or utc(until)>utc(approved_until):
        raise PermissionError("Existing owner approval window required")
    if utc(until)<=now():
        raise PermissionError("Owner approval expired. Renew live authorization.")
    plan=callback_approval(record,config,contact,route,until,now(),calling_for(contact))
    return record,config,rr,route,plan

# Only explicitly recognized validation messages may reach the browser.
CALLBACK_REASONS={
    "A meeting is not called by the AI":"This is a meeting. The AI does not call at this time.",
    "Invalid callback links":"Invalid follow-up or rule. Refresh the list.",
    "Callback source unavailable":"Follow-up or automation rule is missing.",
    "Contact timezone required":"Set the timezone on this contact first.",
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
    "A live execution already exists for this follow-up":"A call is already planned. See Follow-ups.",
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
        return {"available":False,"reason":"More than 100 callback rules. Pause the ones you do not use in Automation."}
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
def renew_time(follow_up,expected_modified):
    """A missed follow-up gets the present time. It is approved afterwards like any other one."""
    callback_gate()
    from abenext_engage.gemini_setup import protected_post
    if not protected_post() or not valid_id(follow_up):frappe.throw("Protected request required",frappe.PermissionError)
    from zoneinfo import ZoneInfo
    with lock():
        doc=frappe.get_doc(FOLLOW,follow_up,for_update=True)
        if doc.status!="Pending" or str(doc.modified)!=str(expected_modified) or frappe.db.exists(DT,live_job_id(follow_up)) or doc.get("activity")=="Meeting":
            return {"renewed":False,"reason":"This follow-up was changed. Reload the page and try again."}
        local=(now()+dt.timedelta(minutes=2)).astimezone(ZoneInfo(doc.timezone))
        doc.due_date,doc.due_time=local.date().isoformat(),local.strftime("%H:%M:00")
        doc.save(ignore_permissions=True)
        frappe.db.commit()
    return {"renewed":True}


@frappe.whitelist(methods=["POST"])
def authorize_callback(follow_up,rule,approval_digest,rule_revision,contact_permission=False,charges_confirmed=False,confirmation=None):
    callback_gate()
    from abenext_engage.gemini_setup import protected_post
    if (not protected_post() or confirmation!="AUTHORIZE_SCHEDULED_CALLBACK"
            or contact_permission is not True or charges_confirmed is not True):
        frappe.throw("Explicit recipient permission and charges authorization required",frappe.PermissionError)
    with lock():
        doc=schedule(follow_up,rule,(approval_digest,rule_revision))
        frappe.db.commit()
        return public(doc)

def schedule(follow_up,rule,seen=None):
    """Store one approved call. The caller holds the lock and commits.
    seen is what the owner approved on screen; without it, the owner's standing approval applies."""
    if seen is None:
        from abenext_engage.auto_callbacks import enabled
        if not enabled():raise PermissionError("Standing approval required")
    name=live_job_id(follow_up)
    if frappe.db.exists(DT,name):
        raise ValueError("A live execution already exists; review Execution Monitor")
    record,config,rr,route,plan=exact_callback(follow_up,rule,for_update=True)
    if (seen is not None and seen!=(plan["digest"],rr)) or utc(plan["scheduled_utc"])<now()-dt.timedelta(minutes=5):
        raise ValueError("Callback approval or schedule changed; review again")
    ring=dt.datetime.fromisoformat(plan["scheduled_local"])
    doc=frappe.get_doc({"doctype":DT,"follow_up":follow_up,"rule":rule,
             "action_type":"Callback","scheduled_utc":utc(plan["scheduled_utc"]).isoformat(timespec="microseconds"),
             "state":"Scheduled","attempts":0,"last_outcome":"Not attempted",
             "reason":"Approved. Will be called on "+str(ring.day)+ring.strftime(" %b at %H:%M")+".","rule_revision":rr,
             "follow_revision":record["modified"],"mode":LIVE_MODE,"approval_digest":plan["digest"],
             "approval_until":plan["until"],"approved_route_digest":plan["route_digest"]})
    doc.flags.engage_callback_write=True
    doc.insert(ignore_permissions=True,set_name=name)
    if doc.name!=name:raise RuntimeError("Callback identity mismatch")
    return doc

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
        callback_write(doc,{"state":"Cancelled","last_outcome":"Cancelled","reason":"You cancelled this call. To call later, edit it and set a new time."})
        frappe.db.commit()
        return public(doc)

def check_callback(doc,*,for_update=False):
    record,config,rr,route,plan=exact_callback(doc.follow_up,doc.rule,doc.approval_until,for_update=for_update)
    if (rr!=doc.rule_revision or record["modified"]!=doc.follow_revision or plan["digest"]!=doc.approval_digest
            or route["digest"]!=doc.approved_route_digest):
        raise PermissionError("Approved sources or route changed")
    contact=frappe.db.get_value("ABX Engage Contact",record["contact"],["mobile_number","timezone"],as_dict=True)
    # The approved number includes the one resolved from a linked Connect customer.
    return record,config,route,plan,calling_for({"mobile_number":plan["number"],"timezone":contact.timezone})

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
                        _,config,route,_,calling=check_callback(doc,for_update=True)
                        change=callback_result(terminal,doc.attempts,config,now(),doc.approval_until,route["settings"]["max_seconds"],calling)
                    except (ValueError,PermissionError):
                        change={"state":"Blocked","last_outcome":{"busy":"Busy","no-answer":"No answer","failed":"Failed","canceled":"Cancelled"}.get(terminal,"Uncertain"),"reason":"Approval or source unavailable; no retry"}
                    callback_write(doc,change)
                    if doc.state=="Blocked" and doc.last_outcome in ("No answer","Busy"):
                        # The call result is kept even if the next follow-up cannot be made.
                        frappe.db.savepoint("engage_next_follow_up")
                        try:
                            from abenext_engage.unanswered_followups import after_callback
                            new=after_callback(doc,"out:"+callback_request(doc.name,doc.attempts))
                            if new:callback_write(doc,{"reason":"Not answered; new follow-up created for "+str(new.due_date)+" "+str(new.due_time)[:5]})
                        except Exception:
                            frappe.db.rollback(save_point="engage_next_follow_up")
                            frappe.log_error(title="Engage: next follow-up not created")
            frappe.db.commit()
        names=frappe.get_all(DT,filters={"mode":LIVE_MODE,"state":["in",["Scheduled","Retry scheduled"]],
                              "scheduled_utc":["<=",now().isoformat(timespec="microseconds")]},
                              pluck="name",order_by="scheduled_utc asc, name asc",limit_page_length=50)
        for name in names:
            doc=frappe.get_doc(DT,name)
            try:
                record,config,route,plan,calling=check_callback(doc,for_update=True)
                stamp=now()
                from abenext_engage.calling_hours import is_open
                if not is_open(stamp,*calling):raise ValueError("Outside working hours")
                if stamp>utc(doc.scheduled_utc)+dt.timedelta(minutes=5):
                    raise ValueError("Missed callback window")
                if stamp+dt.timedelta(seconds=route["settings"]["max_seconds"]+60)>utc(doc.approval_until):
                    raise ValueError("Approval expires before call can finish")
                if doc.attempts>=plan["max_attempts"]:raise ValueError("Attempt limit reached")
            except (ValueError,PermissionError):
                callback_write(doc,{"state":"Blocked","reason":"Not called: the time passed or something changed after approval. Edit it and set a new time."})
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
                _,_,fresh,current,calling=check_callback(doc,for_update=True)
                if now()>utc(doc.scheduled_utc)+dt.timedelta(minutes=5) or not is_open(now(),*calling) or now()+dt.timedelta(seconds=fresh["settings"]["max_seconds"]+60)>utc(doc.approval_until):
                    raise PermissionError("Callback window expired")
                result=exchange(private_dir(),{"action":"scheduled_callback","agent":fresh["agent"],
                    "revision":fresh["revision"],"route_digest":fresh["digest"],"number":current["number"],
                    "purpose":current["subject"],"request":request,
                    "contact_permission":True,"charges_confirmed":True,
                    "confirmation":"AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES"},timeout=60)
                from abenext_engage.call_problems import short
                if result.get("submitted") is False and result.get("uncertain") is False and result.get("reason"):
                    # It never rang: the line is free again and the reason is known.
                    callback_write(doc,{"state":"Blocked","last_outcome":"Failed","reason":short(result["reason"])})
                elif result.get("submitted") is not True:
                    callback_write(doc,{"reason":"Submission not confirmed; reconcile exact request; no automatic redial"})
                frappe.db.commit()
                return {"enabled":True,"submitted":result.get("submitted") is True}
            except Exception:
                frappe.db.rollback()
                # The durable claim remains even if no result was recorded.
                return {"enabled":True,"submitted":False,"reason":"Submission unconfirmed; no automatic redial"}
        return {"enabled":True,"submitted":False}
