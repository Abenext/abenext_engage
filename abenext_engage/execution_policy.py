"""Approval, identity and retry rules for live callbacks. No dialling here."""
import datetime as dt
import hashlib
from abenext_engage.agent_policy import valid_id
from abenext_engage.e3_policy import preview, validate_rule

def utc(value):
    if not isinstance(value,str):
        raise ValueError("Invalid UTC schedule")
    parsed=dt.datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset()!=dt.timedelta(0):
        raise ValueError("UTC offset required")
    return parsed


LIVE_MODE="Approved callback"

def live_job_id(follow_up):
    if not valid_id(follow_up):
        raise ValueError("Invalid follow-up identity")
    # One live job per follow-up, independent of rule selection.
    return hashlib.sha256(("live:"+follow_up).encode()).hexdigest()[:32]

def new_time(state,changed):
    """What an edit does to a follow-up that has a call: keep, wait or replace."""
    if state=="Awaiting outcome":return "wait" if changed else "keep"
    return "replace" if changed or state=="Scheduled" else "keep"

def callback_request(job,attempt):
    if not valid_id(job) or type(attempt) is not int or attempt<1:
        raise ValueError("Invalid callback attempt")
    return hashlib.sha256(("callback:"+job+":"+str(attempt)).encode()).hexdigest()[:32]

def callback_subject(value):
    from abenext_engage.e2_policy import text_value
    return text_value(value,100,True)

def callback_route_allowed(route):
    return (route.get("authorized") is True and route.get("callback_dispatch_allowed") is True
            and (route.get("authorization_mode")=="local-owner"
                 or (route.get("authorization_mode")=="central" and route.get("central_callback_entitled") is True)))


def callback_number_policy(route):
    """Commercial sites follow their saved number policy, like a hand-started call.
    The exact number is still shown and approved for every follow-up."""
    return route.get("authorization_mode")=="central" or route["settings"]["outgoing_mode"]=="approved"


def first_call(plan,calling):
    """Move a planned time into working hours. calling is (timezone, hours) or None."""
    if not calling:return plan
    from zoneinfo import ZoneInfo
    from abenext_engage.calling_hours import next_open
    due=utc(plan["scheduled_utc"])
    when=next_open(due,*calling)
    return {**plan,"scheduled_utc":when.isoformat(),"scheduled_local":when.astimezone(ZoneInfo(calling[0])).isoformat()}


def central_callback_until(record,rule,route,now,calling=None):
    """Bounded deterministic approval window, never an extension of a signed grant.
    The first call must fit in 24 hours; its agreed retries may continue on the next working day."""
    rule=validate_rule(rule)
    plan=preview(record,rule,now)
    if plan["state"] not in ("Due","Scheduled"):
        raise PermissionError("Pending active callback required")
    due=utc(first_call(plan,calling)["scheduled_utc"])
    duration=route["settings"]["max_seconds"]+60
    last=due
    for _ in range(rule["max_retries"]):
        last+=dt.timedelta(seconds=300+duration,minutes=rule["retry_minutes"])
        if calling:
            from abenext_engage.calling_hours import next_open
            last=next_open(last,*calling)
    end=last+dt.timedelta(seconds=300+duration)
    if due+dt.timedelta(seconds=300+duration)>now+dt.timedelta(hours=24) or end<=now:
        raise PermissionError("Commercial callback must fit within the next 24 hours")
    return end.isoformat(timespec="microseconds")


def callback_approval(record,rule,contact,route,until,now,calling=None):
    import json
    from abenext_engage.live_phone_policy import permits
    rule=validate_rule(rule)
    plan=preview(record,rule,now)
    if rule["action_type"]!="Callback" or plan["state"] not in ("Due","Scheduled"):
        raise PermissionError("Pending active callback required")
    if not callback_route_allowed(route):
        raise PermissionError("Approved callback authorization required")
    plan=first_call(plan,calling)
    if route["settings"].get("automatic_greeting") is not True:
        raise PermissionError("Enable the saved automatic greeting for scheduled callbacks")
    if not callback_number_policy(route) or not permits(route["settings"],"outgoing",contact.get("mobile_number")):
        raise PermissionError("Contact mobile number must be approved")
    if contact.get("status")!="Active" or record.get("contact")!=contact.get("name"):
        raise PermissionError("Active exact contact required")
    subject=callback_subject(record["subject"])
    end=utc(until)
    scheduled=utc(plan["scheduled_utc"])
    if not now<end or max(now,scheduled)+dt.timedelta(seconds=route["settings"]["max_seconds"]+60)>end:
        raise PermissionError("Call must fit within the existing owner approval window")
    payload={"follow_up":record["name"],"follow_revision":record["modified"],
             "subject":subject,"contact":contact["name"],"contact_revision":contact["modified"],
             "number":contact["mobile_number"],"rule":rule,"route_digest":route["digest"],
             "until":until,"due":plan["scheduled_utc"],"commitment":record.get("commitment") or "",
             "commitment_revision":record.get("commitment_revision") or ""}
    if record.get("call_review"):
        payload.update(call_review=record["call_review"],review_revision=record.get("review_revision") or "")
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return {"digest":digest,"number":contact["mobile_number"],"subject":subject,
            "scheduled_utc":plan["scheduled_utc"],"scheduled_local":plan["scheduled_local"],
            "until":until,"max_attempts":1+rule["max_retries"],"max_seconds":route["settings"]["max_seconds"],
            "route_digest":route["digest"]}

def callback_result(terminal,attempts,rule,now,until,max_seconds,calling=None):
    """Only independently confirmed busy/no-answer may produce another attempt."""
    rule=validate_rule(rule)
    if terminal=="completed":
        return {"state":"Completed","last_outcome":"Completed","reason":"Carrier call completed; review follow-up outcome before closing task"}
    if terminal in ("busy","no-answer"):
        outcome="Busy" if terminal=="busy" else "No answer"
        next_time=now+dt.timedelta(minutes=rule["retry_minutes"])
        if calling:
            from abenext_engage.calling_hours import next_open
            next_time=next_open(next_time,*calling)
        from zoneinfo import ZoneInfo
        local=next_time.astimezone(ZoneInfo(calling[0]) if calling else dt.timezone.utc)
        again=str(local.day)+local.strftime(" %b at %H:%M")+("" if calling else " UTC")
        if 1<=attempts<=rule["max_retries"] and next_time+dt.timedelta(seconds=max_seconds+60)<=utc(until):
            return {"state":"Retry scheduled","last_outcome":outcome,"scheduled_utc":next_time.isoformat(timespec="microseconds"),"reason":("The line was busy or the phone refused the call" if terminal=="busy" else "The phone was called but not answered")+"; next call "+again}
        return {"state":"Blocked","last_outcome":outcome,"reason":"Retry limit or approval window reached"}
    return {"state":"Blocked","last_outcome":{"failed":"Failed","canceled":"Cancelled"}.get(terminal,"Uncertain"),"reason":"No automatic retry for this outcome"}
