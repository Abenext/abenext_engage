"""Extract one explicitly agreed, dated callback draft from consented call evidence.
Model output is untrusted; no model output is permission to dial or write a task.
"""
import datetime as dt
import hashlib
import json
import re
from zoneinfo import ZoneInfo
from abenext_engage.e2_policy import text_value, local_due, validate_record
from abenext_engage.agent_policy import valid_id

PREFIX="ABX_COMMITMENT_V1:"
FIELDS={"subject","due_date","due_time","timezone","caller_quote"}

def candidate(value):
    if not isinstance(value,dict) or set(value)!=FIELDS:
        raise ValueError("Invalid commitment draft")
    subject=text_value(value["subject"],100,True)
    quote=text_value(value["caller_quote"],240,True)
    if not all(isinstance(value[k],str) for k in ("due_date","due_time","timezone")):
        raise ValueError("Explicit date, time and timezone required")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value["due_date"]) or not re.fullmatch(r"\d{2}:\d{2}(?::\d{2})?",value["due_time"]):
        raise ValueError("Absolute callback schedule required")
    zone=text_value(value["timezone"],100,True)
    day,clock=local_due(value["due_date"],value["due_time"],zone)
    return {"subject":subject,"due_date":day,"due_time":clock,"timezone":zone,"caller_quote":quote}

def verify_quote(item,entries):
    if not isinstance(entries,list) or not any(
        isinstance(e,dict) and e.get("role")=="tester" and isinstance(e.get("text"),str)
        and item["caller_quote"] in e["text"] for e in entries):
        raise ValueError("Caller evidence is missing")
    return item

def encode_review(answer,entries):
    if not isinstance(answer,str) or len(answer)>6000:
        raise ValueError("Invalid AI review")
    value=json.loads(answer)
    if not isinstance(value,dict) or set(value)!={"summary","commitment"}:
        raise ValueError("Invalid AI review fields")
    summary=text_value(value["summary"],400,True)
    if summary.startswith(PREFIX):raise ValueError("Reserved review format")
    if value["commitment"] is None:
        return summary
    try:
        item=verify_quote(candidate(value["commitment"]),entries)
    except (ValueError,TypeError,OverflowError):
        # Invalid or unsupported model output can never become a task.
        return summary
    result=PREFIX+json.dumps({"summary":summary,"commitment":item},ensure_ascii=False,separators=(",",":"))
    if len(result)>1000:
        return summary
    return result

def decode_review(value,entries):
    if not isinstance(value,str) or not value.startswith(PREFIX) or len(value)>1000:
        raise ValueError("No structured commitment draft")
    data=json.loads(value[len(PREFIX):])
    if not isinstance(data,dict) or set(data)!={"summary","commitment"}:
        raise ValueError("Invalid saved review")
    return {"summary":text_value(data["summary"],400,True),
            "commitment":verify_quote(candidate(data["commitment"]),entries)}

def task_ids(request):
    from abenext_engage.live_call_ledger import REQUEST
    if not isinstance(request,str) or not REQUEST.fullmatch(request):
        raise ValueError("Invalid call identity")
    return {kind:hashlib.sha256(("live-commitment-v1:"+kind+":"+request).encode()).hexdigest()[:32]
            for kind in ("review","commitment","followup")}

def task_values(item,contact,ids,now):
    item=candidate(item)
    if not valid_id(contact) or not isinstance(now,dt.datetime) or now.tzinfo is None:
        raise ValueError("Exact contact and UTC clock required")
    due=dt.datetime.combine(dt.date.fromisoformat(item["due_date"]),dt.time.fromisoformat(item["due_time"]),ZoneInfo(item["timezone"]))
    if due<=now:
        raise ValueError("Agreed callback time has passed")
    schedule={k:item[k] for k in ("subject","due_date","due_time","timezone")}
    # Persist only the approved task details, not the transcript, quote or AI summary.
    return {
        "review":validate_record("reviews",{"contact":contact,"agent":"","call_log":"",
            "review_title":"AI follow-up: "+item["subject"][:80],
            "outcome":"Commitment made","summary":"Operator reviewed the consented AI callback draft and confirmed the agreed purpose and schedule.",
            "status":"Reviewed"}),
        "commitment":validate_record("commitments",{"contact":contact,"call_review":ids["review"],**schedule,"status":"Pending"}),
        "followup":validate_record("followups",{"contact":contact,"commitment":ids["commitment"],**schedule,
            "notes":"Created from reviewed consented AI commitment; no call authorized.","status":"Pending"})}
