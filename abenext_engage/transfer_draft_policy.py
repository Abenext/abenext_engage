"""Offline configuration draft only. Not a dialer or runtime authorization."""
import re
from abenext_engage.live_phone_policy import valid_number

KINDS=("mobile","landline","3cx","sip","pbx","queue")
STRATEGIES=("sequential","round_robin","simultaneous")
TRIGGERS=("human_requested","unrecognized","no_answer","complex_query")
FIELDS={"enabled","strategy","destinations","failed_attempts","ring_timeout","triggers"}

def defaults():
    return {"enabled":False,"strategy":"sequential","destinations":[],
            "failed_attempts":2,"ring_timeout":20,"triggers":list(TRIGGERS)}

def validate(value):
    if not isinstance(value,dict) or set(value)!=FIELDS or type(value["enabled"]) is not bool:
        raise ValueError("Complete transfer draft required")
    if value["strategy"] not in STRATEGIES:
        raise ValueError("Invalid strategy")
    for k,lo,hi in (("failed_attempts",1,3),("ring_timeout",10,30)):
        if type(value[k]) is not int or not lo<=value[k]<=hi:
            raise ValueError("Invalid transfer limit")
    triggers=value["triggers"]
    if not isinstance(triggers,list) or any(t not in TRIGGERS for t in triggers) or len(set(triggers))!=len(triggers):
        raise ValueError("Invalid triggers")
    rows=value["destinations"]
    if not isinstance(rows,list) or len(rows)>10:
        raise ValueError("Up to ten destinations")
    if value["enabled"] and (not rows or not triggers):
        raise ValueError("Enabled draft requires destinations and triggers")
    seen=set()
    clean=[]
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"kind","label","destination"}:
            raise ValueError("Complete destination required")
        kind,label,dest=row["kind"],row["label"],row["destination"]
        if kind not in KINDS or not isinstance(label,str) or not 1<=len(label.strip())<=60 or any(ord(c)<32 for c in label):
            raise ValueError("Invalid destination label or type")
        if kind in ("mobile","landline"):
            if not valid_number(dest):
                raise ValueError("Use E.164 telephone numbers")
            identity=("phone",dest)
        else:
            # An administrator-defined reference, not a directly dialable SIP URI.
            # Provider-specific mapping must be separately configured and approved.
            if not isinstance(dest,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}",dest):
                raise ValueError("Use a configured PBX route reference")
            identity=("pbx",dest.casefold())
        if identity in seen:
            raise ValueError("Duplicate transfer destination")
        seen.add(identity)
        clean.append({"kind":kind,"label":label.strip(),"destination":dest})
    return {**value,"destinations":clean,"triggers":[t for t in TRIGGERS if t in triggers]}
