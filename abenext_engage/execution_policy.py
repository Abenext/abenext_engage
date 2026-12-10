"""Persisted simulated execution state machine; no dial, message or delivery adapter."""
import datetime as dt
import hashlib
from abenext_engage.agent_policy import valid_id
from abenext_engage.e3_policy import preview, validate_rule, RETRYABLE

MODE="Simulation only"
OUTCOMES=("Completed","No answer","Busy","Failed","Uncertain","Declined","Cancelled")
TERMINAL=("Completed","Blocked","Cancelled")


def job_id(follow_up,rule):
    if not valid_id(follow_up) or not valid_id(rule):
        raise ValueError("Invalid execution links")
    return hashlib.sha256((follow_up+":"+rule).encode()).hexdigest()[:32]


def allowed(site,apps,user,flag,e1_flag):
    return (isinstance(site,str) and site.lower().rstrip(".")!="abenext.com"
            and set(apps)=={"frappe","abenext_engage"} and user=="Administrator"
            and type(flag) is int and flag==1
            and (e1_flag is None or type(e1_flag) is int and e1_flag==0))


def utc(value):
    if not isinstance(value,str):
        raise ValueError("Invalid UTC schedule")
    parsed=dt.datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset()!=dt.timedelta(0):
        raise ValueError("UTC offset required")
    return parsed


def evaluate(record,rule,job,now,rule_revision,follow_revision):
    if job["state"] not in ("Scheduled","Retry scheduled"):
        return {}
    if job["rule_revision"]!=rule_revision or job["follow_revision"]!=follow_revision:
        return {"state":"Blocked","reason":"Source changed; review required"}
    eligibility=preview(record,rule,now)
    if eligibility["state"]=="Blocked":
        return {"state":"Blocked","reason":eligibility["reason"]}
    if utc(job["scheduled_utc"])>now:
        return {}
    rule=validate_rule(rule)
    if job["attempts"]>=1+rule["max_retries"]:
        return {"state":"Blocked","reason":"Attempt limit reached"}
    if rule["action_type"]=="Reminder":
        return {"state":"Completed","attempts":job["attempts"]+1,
                "last_outcome":"Completed","reason":"Internal reminder simulation completed; no notification sent"}
    return {"state":"Awaiting outcome","attempts":job["attempts"]+1,
            "reason":"Simulated callback started; enter fictional outcome"}


def outcome_transition(record,rule,job,now,outcome,rule_revision,follow_revision):
    if job["state"]!="Awaiting outcome" or outcome not in OUTCOMES:
        raise ValueError("No pending simulated outcome or invalid outcome")
    if job["rule_revision"]!=rule_revision or job["follow_revision"]!=follow_revision:
        return {"state":"Blocked","last_outcome":outcome,"reason":"Source changed; no retry"}
    rule=validate_rule(rule)
    eligible=preview(record,rule,now)
    if eligible["state"]=="Blocked":
        return {"state":"Blocked","last_outcome":outcome,"reason":eligible["reason"]}
    if outcome=="Completed":
        return {"state":"Completed","last_outcome":outcome,"reason":"Simulated callback completed"}
    if outcome=="Cancelled":
        return {"state":"Cancelled","last_outcome":outcome,"reason":"Cancelled by test operator"}
    if outcome in RETRYABLE and rule["action_type"]=="Callback" and 1<=job["attempts"]<=rule["max_retries"]:
        return {"state":"Retry scheduled","last_outcome":outcome,
                "scheduled_utc":(now+dt.timedelta(minutes=rule["retry_minutes"])).astimezone(dt.timezone.utc).isoformat(timespec="microseconds"),
                "reason":"Retry scheduled after confirmed fictional outcome"}
    return {"state":"Blocked","last_outcome":outcome,"reason":"Outcome or retry limit prohibits retry"}


LIVE_MODE="Approved callback"

def live_job_id(follow_up):
    if not valid_id(follow_up):
        raise ValueError("Invalid follow-up identity")
    # One live job per follow-up, independent of rule selection.
    return hashlib.sha256(("live:"+follow_up).encode()).hexdigest()[:32]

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


def central_callback_until(record,rule,route,now):
    """Bounded deterministic approval window, never an extension of a signed grant."""
    rule=validate_rule(rule)
    plan=preview(record,rule,now)
    if plan["state"] not in ("Due","Scheduled"):
        raise PermissionError("Pending active callback required")
    due=utc(plan["scheduled_utc"])
    duration=route["settings"]["max_seconds"]+60
    end=due+dt.timedelta(seconds=300+duration*(1+rule["max_retries"])+60*rule["retry_minutes"]*rule["max_retries"])
    if end>now+dt.timedelta(hours=24) or end<=now:
        raise PermissionError("Commercial callback must fit within the next 24 hours")
    return end.isoformat(timespec="microseconds")


def callback_approval(record,rule,contact,route,until,now):
    import json
    from abenext_engage.live_phone_policy import permits
    rule=validate_rule(rule)
    plan=preview(record,rule,now)
    if rule["action_type"]!="Callback" or plan["state"] not in ("Due","Scheduled"):
        raise PermissionError("Pending active callback required")
    if not callback_route_allowed(route):
        raise PermissionError("Approved callback authorization required")
    if route["settings"].get("automatic_greeting") is not True:
        raise PermissionError("Enable the saved automatic greeting for scheduled callbacks")
    if route["settings"]["outgoing_mode"]!="approved" or not permits(route["settings"],"outgoing",contact.get("mobile_number")):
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

def callback_result(terminal,attempts,rule,now,until,max_seconds):
    """Only independently confirmed busy/no-answer may produce another attempt."""
    rule=validate_rule(rule)
    if terminal=="completed":
        return {"state":"Completed","last_outcome":"Completed","reason":"Carrier call completed; review follow-up outcome before closing task"}
    if terminal in ("busy","no-answer"):
        outcome="Busy" if terminal=="busy" else "No answer"
        next_time=now+dt.timedelta(minutes=rule["retry_minutes"])
        if 1<=attempts<=rule["max_retries"] and next_time+dt.timedelta(seconds=max_seconds+60)<=utc(until):
            return {"state":"Retry scheduled","last_outcome":outcome,"scheduled_utc":next_time.isoformat(timespec="microseconds"),"reason":"Confirmed carrier outcome; retry within approval"}
        return {"state":"Blocked","last_outcome":outcome,"reason":"Retry limit or approval window reached"}
    return {"state":"Blocked","last_outcome":{"failed":"Failed","canceled":"Cancelled"}.get(terminal,"Uncertain"),"reason":"No automatic retry for this outcome"}
