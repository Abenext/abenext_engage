"""Bounded transcript-to-draft policy for isolated fictional calls only."""
import datetime as dt
import re
from abenext_engage.e2_policy import text_value

def transcript_source(evidence,now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    if not isinstance(evidence,dict) or evidence.get("carrier_status") not in ("completed","busy","failed","no-answer","canceled"):
        raise ValueError("Terminal call evidence required")
    expiry=dt.datetime.fromisoformat(evidence["artifact_delete_by_utc"])
    if expiry.tzinfo is None or expiry<=now:
        raise ValueError("Transcript retention expired")
    entries=evidence.get("transcript")
    if not isinstance(entries,list) or not 1<=len(entries)<=100:
        raise ValueError("Transcript unavailable")
    lines=[]
    for entry in entries:
        if not isinstance(entry,dict) or entry.get("role") not in ("tester","agent") or not isinstance(entry.get("text"),str) or len(entry["text"])>2000:
            raise ValueError("Unexpected transcript entry")
        text=entry["text"].strip()
        if text:
            lines.append(entry["role"]+": "+text)
    if not lines or not any(line.startswith("tester: ") for line in lines):
        raise ValueError("Tester transcript unavailable")
    content="\n".join(lines)
    if len(content)>10000:
        raise ValueError("Transcript too long for bounded review")
    return {"title":"Authorized fictional call transcript","faq_question":"","content":content}

def payload(evidence,model,language,now=None):
    if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./:-]{0,119}",model):
        raise ValueError("Invalid model")
    if language not in ("English","Urdu","English + Urdu"):
        raise ValueError("Invalid language")
    return {"model":model,"language":language,"question":"Summarize the fictional call in at most 600 characters. Distinguish confirmed statements from uncertainty. Include a commitment only if explicitly stated; never invent a date, amount, outcome or action. If information is missing, say so. Plain text only.","source":transcript_source(evidence,now),"previous_turns":[]}

def draft(value):
    return text_value(value,1000,True)
