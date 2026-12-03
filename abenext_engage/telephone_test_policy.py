"""Bounded independent test-plan validation. Never authorizes dispatch."""
from abenext_engage.live_phone_policy import valid_number
from abenext_engage.agent_policy import valid_id

FIELDS={"number","direction","seconds","greeting","recording","transcript","summary","artifact_consent"}

def validate(plan,calling_number):
    if not isinstance(plan,dict) or set(plan)!=FIELDS:
        raise ValueError("Exact test plan required")
    if not valid_number(plan["number"]) or plan["number"]==calling_number:
        raise ValueError("Distinct international test number required")
    if plan["direction"] not in ("incoming","outgoing"):
        raise ValueError("Choose one test direction")
    if type(plan["seconds"]) is not int or not 30<=plan["seconds"]<=60:
        raise ValueError("Test duration must be 30–60 seconds")
    for k in ("greeting","recording","transcript","summary","artifact_consent"):
        if type(plan[k]) is not bool:
            raise ValueError("Explicit boolean test options required")
    if plan["summary"] and not plan["transcript"]:
        raise ValueError("Summary needs transcript")
    if any(plan[k] for k in ("recording","transcript","summary")) and not plan["artifact_consent"]:
        raise ValueError("Separate artifact permission required")
    return dict(plan)

def check_request(agent,confirmation,recipient_permission,charges_confirmed):
    if not valid_id(agent) or confirmation!="CHECK_TELEPHONE_TEST_READINESS" or recipient_permission is not True or charges_confirmed is not True:
        raise PermissionError("Explicit operator permission and charges confirmation required")
