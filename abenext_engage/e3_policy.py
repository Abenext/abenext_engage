"""Offline scheduling and retry planning only. No execution, network or scheduler hooks."""
import datetime as dt
import re
from zoneinfo import ZoneInfo
from abenext_engage.e2_policy import local_due, text_value

RULE_FIELDS = ("rule_name", "action_type", "lead_minutes", "max_retries", "retry_minutes", "status")
OUTCOMES = ("Not attempted", "Completed", "No answer", "Busy", "Failed", "Uncertain", "Declined", "Cancelled")
RETRYABLE = ("No answer", "Busy")


def integer(value, lower, upper):
    if type(value) is bool or not re.fullmatch(r"[0-9]{1,6}", str(value)):
        raise ValueError("Enter a whole number")
    value = int(value)
    if not lower <= value <= upper:
        raise ValueError(f"Value must be between {lower} and {upper}")
    return value


def validate_rule(values):
    if not isinstance(values, dict) or set(values) - set(RULE_FIELDS):
        raise ValueError("Invalid rule fields")
    action = values.get("action_type")
    status = values.get("status")
    if action not in ("Callback", "Reminder") or status not in ("Draft", "Paused"):
        raise ValueError("Invalid action or status")
    return {
        "rule_name": text_value(values.get("rule_name"), 100, True),
        "action_type": action,
        "lead_minutes": integer(values.get("lead_minutes", 0), 0, 10080) if action == "Reminder" else 0,
        "max_retries": integer(values.get("max_retries", 0), 0, 5) if action == "Callback" else 0,
        "retry_minutes": integer(values.get("retry_minutes", 30), 1, 1440),
        "status": status,
    }


def due_utc(record):
    # Frappe Time can be returned as timedelta, including an unpadded hour.
    raw = record["due_time"]
    if isinstance(raw, dt.timedelta):
        seconds = raw.total_seconds()
        if seconds != int(seconds) or not 0 <= seconds < 86400:
            raise ValueError("Invalid stored time")
        raw = f"{int(seconds)//3600:02}:{int(seconds)%3600//60:02}:{int(seconds)%60:02}"
    elif isinstance(raw, str) and re.fullmatch(r"\d:\d{2}(?::\d{2})?", raw):
        raw = "0" + raw
    date, time = local_due(record["due_date"], raw, record["timezone"])
    return dt.datetime.combine(dt.date.fromisoformat(date), dt.time.fromisoformat(time),
                               ZoneInfo(record["timezone"])).astimezone(dt.timezone.utc)


def preview(record, rule, now, outcome="Not attempted", retries_used=0):
    """Calculate one hypothetical action. Never reserve or dispatch."""
    rule = validate_rule(rule)
    retries_used = integer(retries_used, 0, 5)
    if outcome not in OUTCOMES or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Invalid simulation input")
    if record.get("status") != "Pending":
        return {"state": "Blocked", "reason": "Follow-up is not pending", "scheduled_utc": None}
    if record.get("contact_status") != "Active":
        return {"state": "Blocked", "reason": "Contact is inactive or unavailable", "scheduled_utc": None}
    if record.get("commitment") and record.get("commitment_status") != "Pending":
        return {"state": "Blocked", "reason": "Linked commitment is not pending", "scheduled_utc": None}
    if rule["status"] != "Draft":
        return {"state": "Blocked", "reason": "Rule is paused", "scheduled_utc": None}
    due = due_utc(record)
    when = due - dt.timedelta(minutes=rule["lead_minutes"])
    if outcome == "Not attempted":
        if retries_used:
            raise ValueError("Retries used must be zero before first attempt")
        state = "Due" if when <= now else "Scheduled"
        reason = "Initial simulated action"
    elif outcome in RETRYABLE and rule["action_type"] == "Callback" and retries_used < rule["max_retries"]:
        when = max(now, due) + dt.timedelta(minutes=rule["retry_minutes"])
        state = "Retry planned"
        reason = "Hypothetical retry after explicit no-answer or busy outcome"
    else:
        return {"state": "Blocked", "reason": "Outcome or retry limit prohibits retry", "scheduled_utc": None}
    return {"state": state, "reason": reason, "scheduled_utc": when.isoformat(),
            "scheduled_local": when.astimezone(ZoneInfo(record["timezone"])).isoformat(),
            "timezone": record["timezone"], "action_type": rule["action_type"]}
