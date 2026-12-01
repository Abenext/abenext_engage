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
