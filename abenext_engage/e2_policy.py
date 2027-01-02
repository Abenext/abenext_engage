"""Pure validation for E2 synthetic workflow records. No live call or reminder execution."""
import datetime as dt
import json
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from abenext_engage.agent_policy import valid_id

EMAIL = re.compile(r"[^\s@<>\"',;:()\[\]\\]{1,64}@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}")
SPECS = json.loads(r'''{
  "contacts": {
    "doctype": "ABX Engage Contact",
    "fields": {
      "contact_name": {
        "kind": "Data",
        "required": true
      },
      "company_name": {
        "kind": "Data",
        "required": false
      },
      "mobile_number": {
        "kind": "Data",
        "required": false
      },
      "email_id": {
        "kind": "Data",
        "required": false
      },
      "reference": {
        "kind": "Data",
        "required": true
      },
      "timezone": {
        "kind": "Data",
        "required": true
      },
      "status": {
        "kind": "Select",
        "required": true,
        "options": [
          "Active",
          "Inactive"
        ]
      }
    }
  },
  "reviews": {
    "doctype": "ABX Engage Call Review",
    "fields": {
      "contact": {
        "kind": "Link",
        "required": true,
        "options": "ABX Engage Contact"
      },
      "agent": {
        "kind": "Link",
        "required": false,
        "options": "ABX Engage Agent"
      },
      "call_log": {
        "kind": "Link",
        "required": false,
        "options": "ABX Engage Call Log"
      },
      "review_title": {
        "kind": "Data",
        "required": true
      },
      "outcome": {
        "kind": "Select",
        "required": true,
        "options": [
          "Reached",
          "No answer",
          "Follow-up required",
          "Commitment made",
          "Declined",
          "Other"
        ]
      },
      "summary": {
        "kind": "Small Text",
        "required": true
      },
      "status": {
        "kind": "Select",
        "required": true,
        "options": [
          "Draft",
          "Reviewed"
        ]
      }
    }
  },
  "commitments": {
    "doctype": "ABX Engage Commitment",
    "fields": {
      "contact": {
        "kind": "Link",
        "required": true,
        "options": "ABX Engage Contact"
      },
      "call_review": {
        "kind": "Link",
        "required": false,
        "options": "ABX Engage Call Review"
      },
      "subject": {
        "kind": "Data",
        "required": true
      },
      "due_date": {
        "kind": "Date",
        "required": true
      },
      "due_time": {
        "kind": "Time",
        "required": true
      },
      "timezone": {
        "kind": "Data",
        "required": true
      },
      "status": {
        "kind": "Select",
        "required": true,
        "options": [
          "Pending",
          "Fulfilled",
          "Cancelled"
        ]
      }
    }
  },
  "followups": {
    "doctype": "ABX Engage Follow Up",
    "fields": {
      "contact": {
        "kind": "Link",
        "required": true,
        "options": "ABX Engage Contact"
      },
      "commitment": {
        "kind": "Link",
        "required": false,
        "options": "ABX Engage Commitment"
      },
      "call_review": {
        "kind": "Link",
        "required": false,
        "options": "ABX Engage Call Review"
      },
      "subject": {
        "kind": "Data",
        "required": true
      },
      "due_date": {
        "kind": "Date",
        "required": true
      },
      "due_time": {
        "kind": "Time",
        "required": true
      },
      "timezone": {
        "kind": "Data",
        "required": true
      },
      "notes": {
        "kind": "Small Text",
        "required": false
      },
      "status": {
        "kind": "Select",
        "required": true,
        "options": [
          "Pending",
          "Completed",
          "Cancelled"
        ]
      }
    }
  }
}''')


def text_value(value, limit, required):
    if value is None:
        value = ""
    if not isinstance(value, str) or len(value) > limit or any(c in value for c in "<>\x00"):
        raise ValueError("Invalid plain text")
    value = value.strip()
    if required and not value:
        raise ValueError("Required field is missing")
    return value


def normalize_time(value):
    """Accept MariaDB/Frappe time values and HTML wall-clock strings."""
    if isinstance(value, dt.timedelta):
        seconds = value.total_seconds()
        if seconds != int(seconds) or not 0 <= seconds < 86400:
            raise ValueError("Invalid local time")
        seconds = int(seconds)
        return f"{seconds//3600:02}:{seconds%3600//60:02}:{seconds%60:02}"
    if isinstance(value, dt.time):
        if value.tzinfo is not None or value.microsecond:
            raise ValueError("Invalid local time")
        return value.isoformat()
    if isinstance(value, str):
        if re.fullmatch(r"\d:\d{2}(?::\d{2})?", value):
            value = "0" + value
        if re.fullmatch(r"\d{2}:\d{2}(?::\d{2})?", value):
            return dt.time.fromisoformat(value).isoformat()
    raise ValueError("Invalid local time")


def local_due(date, time, zone):
    """Reject ambiguous or nonexistent DST times; require explicit unambiguous wall time."""
    try:
        day = dt.date.fromisoformat(str(date))
        clock = dt.time.fromisoformat(normalize_time(time))
        tz = ZoneInfo(zone)
        if clock.tzinfo is not None or clock.microsecond:
            raise ValueError("Invalid local time")
        naive = dt.datetime.combine(day, clock)
        a = naive.replace(tzinfo=tz, fold=0)
        b = naive.replace(tzinfo=tz, fold=1)
        if a.utcoffset() != b.utcoffset():
            raise ValueError("Ambiguous or nonexistent local time; choose another time")
        if a.astimezone(dt.timezone.utc).astimezone(tz).replace(tzinfo=None) != naive:
            raise ValueError("Nonexistent local time")
        return day.isoformat(), clock.isoformat()
    except (TypeError, ZoneInfoNotFoundError, OverflowError) as exc:
        raise ValueError("Invalid due date, time or timezone") from exc


def validate_record(kind, values):
    if not isinstance(kind, str) or kind not in SPECS or not isinstance(values, dict):
        raise ValueError("Unknown record type")
    fields = SPECS[kind]["fields"]
    if set(values) - set(fields):
        raise ValueError("Unexpected fields")
    result = {}
    for name, spec in fields.items():
        v = values.get(name)
        required = spec["required"]
        typ = spec["kind"]
        if typ == "Link":
            if v in (None, "") and not required:
                v = ""
            elif not valid_id(v):
                raise ValueError("Invalid linked record")
        elif typ == "Select":
            if not isinstance(v, str) or v not in spec["options"]:
                raise ValueError("Invalid selection: " + name)
        elif typ in ("Date", "Time"):
            if v is None or v == "":
                raise ValueError("Date and time are required")
            v = normalize_time(v) if typ == "Time" else str(v)
        else:
            v = text_value(v, 1000 if typ == "Small Text" else 100, required)
        result[name] = v
    if "timezone" in result:
        try:
            ZoneInfo(result["timezone"])
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Use an IANA timezone, e.g. Asia/Karachi")
    if "due_date" in result:
        result["due_date"], result["due_time"] = local_due(result["due_date"], result["due_time"], result["timezone"])
    if kind == "contacts" and result["email_id"] and not EMAIL.fullmatch(result["email_id"]):
        raise ValueError("Enter an email address such as name@example.com")
    if kind == "contacts" and result["mobile_number"]:
        # Keep the same international number format as the live call policy.
        from abenext_engage.live_phone_policy import valid_number
        if not valid_number(result["mobile_number"]):
            raise ValueError("Enter an international mobile number, e.g. +923001234567")
    if kind == "contacts":
        reference = result["reference"]
        if reference.startswith("CONNECT-"):
            if not re.fullmatch(r"CONNECT-[a-f0-9]{64}", reference):
                raise ValueError("Invalid Connect customer reference")
            if result["mobile_number"]:
                raise ValueError("Connect owns the mobile number; do not store a duplicate")
        elif not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,99}", reference):
            raise ValueError("Reference may contain letters, numbers, dot, underscore, slash or hyphen")
    return result

def automatic_followup_values(row,contact_status,review_status=None,review_outcome=None):
    """Build an internal task only, never infer a promise or dispatch a call."""
    if row.get("status")!="Pending" or contact_status!="Active":
        return None
    if row.get("call_review") and (review_status!="Reviewed" or review_outcome not in ("Follow-up required","Commitment made")):
        return None
    return validate_record("followups",{
        "contact":row.get("contact"),"commitment":row.get("name"),
        "subject":row.get("subject"),"due_date":row.get("due_date"),
        "due_time":row.get("due_time"),"timezone":row.get("timezone"),
        "notes":"Automatically created from saved commitment; internal follow-up only.",
        "status":"Pending"})
