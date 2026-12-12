"""Observed test usage only. Unknown is not zero; estimates are not charges."""
import json
import re
from decimal import Decimal, ROUND_HALF_UP
from abenext_engage.e1_policy import TERMINAL

MAX_RECORDS=1000
MAX_RESPONSES=1000
MAX_TOKENS=10_000_000


def token_pair(value):
    if not isinstance(value,dict):
        return None
    a,b=value.get("input_tokens"),value.get("output_tokens")
    if any(type(n) is not int or not 0<=n<=MAX_TOKENS for n in (a,b)):
        return None
    total=value.get("total_tokens")
    if total is not None and (type(total) is not int or total!=a+b):
        return None
    return {"input_tokens":a,"output_tokens":b}


def summarize_responses(values):
    if not isinstance(values,list) or not values or len(values)>MAX_RESPONSES:
        return {"observed_responses":0,"missing_responses":None,"input_tokens":None,"output_tokens":None}
    pairs=[token_pair(v) for v in values]
    valid=[p for p in pairs if p is not None]
    return {"observed_responses":len(valid),"missing_responses":len(pairs)-len(valid),
            "input_tokens":sum(p["input_tokens"] for p in valid) if valid else None,
            "output_tokens":sum(p["output_tokens"] for p in valid) if valid else None}


def seconds(value):
    if isinstance(value,str) and re.fullmatch(r"[0-9]{1,4}",value):
        value=int(value)
    return value if type(value) is int and 0<=value<=3600 else None


def call_meter(evidence):
    if not isinstance(evidence,dict):
        evidence={}
    # Carrier duration only for explicit terminal status, not media duration or rounded billable minutes.
    duration=seconds(evidence.get("duration_seconds")) if isinstance(evidence.get("carrier_status"),str) and evidence.get("carrier_status") in TERMINAL else None
    return {"voice_seconds":duration,**summarize_responses(evidence.get("usage"))}


def parse_object(value):
    if not isinstance(value,str) or len(value)>2_000_000:
        return {}
    try:
        data=json.loads(value)
        return data if isinstance(data,dict) else {}
    except (ValueError,TypeError):
        return {}


def stored_call_meter(raw):
    # Historical raw evidence may contain provider content: only return numeric allowlist.
    evidence=parse_object(raw)
    stored=evidence.get("test_usage")
    if not isinstance(stored,dict):
        return call_meter(evidence)
    count=stored.get("observed_responses")
    missing=stored.get("missing_responses")
    if type(count) is not int or not 0<=count<=MAX_RESPONSES:
        count=0
    if type(missing) is not int or not 0<=missing<=MAX_RESPONSES or missing+count>MAX_RESPONSES:
        missing=None
    a,b=stored.get("input_tokens"),stored.get("output_tokens")
    if not count or any(type(n) is not int or not 0<=n<=count*MAX_TOKENS for n in (a,b)):
        a=b=None
        count=0
        missing=None
    return {"voice_seconds":seconds(stored.get("voice_seconds")) if isinstance(evidence.get("carrier_status"),str) and evidence.get("carrier_status") in TERMINAL else None,
            "observed_responses":count,"missing_responses":missing,"input_tokens":a,"output_tokens":b}


def aggregate(calls,chats):
    if len(calls)>MAX_RECORDS or len(chats)>MAX_RECORDS:
        return {"available":False,"reason":"Range exceeds 1000 records per source; narrow date range"}
    voice=[stored_call_meter(r.get("metrics_json")) for r in calls]
    text=[token_pair(parse_object(r.get("usage_json"))) for r in chats]
    durations=[r["voice_seconds"] for r in voice if r["voice_seconds"] is not None]
    chat_valid=[v for v in text if v is not None]
    call_valid=[r for r in voice if r["input_tokens"] is not None and r["output_tokens"] is not None]
    def total(rows,key):
        return sum(r[key] for r in rows) if rows else None
    return {"available":True,"call_records":len(calls),"duration_records":len(durations),
            "voice_seconds":sum(durations) if durations else None,
            "voice_minutes":format(Decimal(sum(durations))/60,".4f") if durations else None,
            "chat_records":len(chats),"chat_usage_records":len(chat_valid),
            "chat_input_tokens":total(chat_valid,"input_tokens"),"chat_output_tokens":total(chat_valid,"output_tokens"),
            "call_usage_records":len(call_valid),
            "call_input_tokens":total(call_valid,"input_tokens"),"call_output_tokens":total(call_valid,"output_tokens"),
            "call_reported_responses":sum(r["observed_responses"] for r in voice),
            "call_missing_response_counts":sum(r["missing_responses"] for r in voice if r["missing_responses"] is not None),
            "call_unknown_response_records":sum(r["missing_responses"] is None for r in voice),
            "complete_billing":False}


def decimal_value(value,max_value):
    if not isinstance(value,str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,10})(?:\.[0-9]{1,6})?",value):
        raise ValueError("Use nonnegative decimal values up to six decimal places")
    number=Decimal(value)
    if number>max_value:
        raise ValueError("Value exceeds scenario limit")
    return number


def estimate(currency,voice_minutes,voice_rate,input_tokens,input_rate,output_tokens,output_rate):
    if not isinstance(currency,str) or not re.fullmatch(r"[A-Z]{3}",currency):
        raise ValueError("Enter a three-letter scenario currency")
    minutes=decimal_value(voice_minutes,Decimal("10000000"))
    vr=decimal_value(voice_rate,Decimal("100000"))
    counts=[]
    for value in (input_tokens,output_tokens):
        if not isinstance(value,str) or not re.fullmatch(r"[0-9]{1,11}",value):
            raise ValueError("Token counts must be whole numbers")
        counts.append(Decimal(value))
    ir=decimal_value(input_rate,Decimal("100000"))
    outr=decimal_value(output_rate,Decimal("100000"))
    parts=[minutes*vr,counts[0]*ir/1000000,counts[1]*outr/1000000]
    def fmt(n):
        return format(n.quantize(Decimal("0.000001"),rounding=ROUND_HALF_UP),"f")
    return {"currency":currency,"voice_estimate":fmt(parts[0]),"input_estimate":fmt(parts[1]),
            "output_estimate":fmt(parts[2]),"total_estimate":fmt(sum(parts)),
            "mode":"Illustrative blended rates only","actual_charges":None,"commercial_enabled":False}


def gemini_token_pair(value):
    """Use provider-reported total, including billed thinking tokens, never estimate."""
    if not isinstance(value,dict):return None
    prompt=value.get("promptTokenCount")
    total=value.get("totalTokenCount")
    candidates=value.get("candidatesTokenCount")
    if any(type(n) is not int or n<0 for n in (prompt,total,candidates)):
        return None
    if total<prompt+candidates:return None
    return token_pair({"input_tokens":prompt,"output_tokens":total-prompt,"total_tokens":total})


def ai_units_for_responses(values):
    """Registry: ceil((input+output)/1000), minimum 1 for each request.
    No usage evidence, incomplete batches or malformed reports mean unknown.
    """
    if not isinstance(values,list) or not 1<=len(values)<=MAX_RESPONSES:return None
    pairs=[token_pair(v) for v in values]
    if any(p is None for p in pairs):return None
    return sum(max(1,(p["input_tokens"]+p["output_tokens"]+999)//1000) for p in pairs)


def ai_units_from_result(result):
    if not isinstance(result,dict) or result.get("verified") is not True:return None
    if "turns" in result:
        turns=result["turns"]
        usage=result.get("usage_responses")
        if not isinstance(turns,list) or not isinstance(usage,list) or len(turns)!=len(usage):return None
        return ai_units_for_responses(usage)
    return ai_units_for_responses([result.get("usage")])
