"""Offline TwiML review for a moderated, two-person conference.

No endpoints, participant creation, carrier calls, credentials or grants.
Never deliver these documents to a live carrier without durable conference
ownership, signed callback admission, screened participant reservation,
independent carrier reconciliation and verified deadline enforcement.
"""
import re
from xml.etree.ElementTree import Element,SubElement,tostring
from abenext_engage.live_media_service import origin
from abenext_engage.live_call_ledger import DIGEST,Denied

HOLD_HASH="070e2a36e66d2aff9f966f3dd9e898e3d77fdf2e863e834a87f7526204964c22"

def review_plan(public_origin,room_nonce,approved_hold_hash,remaining_seconds,*,screened_choice=False):
    """Illustrate exact same-origin hold and parent/representative TwiML.

    The caller-supplied nonce is a fictional reservation identifier in review.
    A positive screened_choice is simulated evidence, NOT live consent.
    No representative document is returned before that review choice.
    """
    base=origin(public_origin)
    if (not isinstance(room_nonce,str) or not re.fullmatch(r"[0-9a-f]{32}",room_nonce)
            or approved_hold_hash!=HOLD_HASH
            or type(remaining_seconds) is not int or not 10<=remaining_seconds<=90
            or type(screened_choice) is not bool):
        raise Denied("Exact bounded conference review required")
    room="engage-review-"+room_nonce
    root=Element("Response")
    dial=SubElement(root,"Dial",timeLimit=str(remaining_seconds),record="do-not-record",
        action=base+"/engage-live/conference-result",method="POST")
    SubElement(dial,"Conference",startConferenceOnEnter="false",endConferenceOnExit="true",
        maxParticipants="2",beep="false",record="do-not-record",participantLabel="caller",
        waitUrl=base+"/engage-live/conference-wait",waitMethod="POST",
        statusCallback=base+"/engage-live/conference-status",statusCallbackMethod="POST",
        statusCallbackEvent="start end join leave").text=room
    wait=Element("Response")
    SubElement(wait,"Play",loop="1").text=base+"/engage-live/hold-audio/"+HOLD_HASH+".wav"
    SubElement(wait,"Redirect",method="POST").text=base+"/engage-live/conference-wait"
    representative=None
    if screened_choice:
        agent=Element("Response")
        leg=SubElement(agent,"Dial",timeLimit=str(remaining_seconds),record="do-not-record")
        SubElement(leg,"Conference",startConferenceOnEnter="true",endConferenceOnExit="true",
            maxParticipants="2",beep="false",record="do-not-record",participantLabel="representative",
            waitUrl="").text=room
        representative=tostring(agent,encoding="unicode")
    return {"parent_twiml":tostring(root,encoding="unicode"),
        "wait_twiml":tostring(wait,encoding="unicode"),"representative_twiml":representative,
        "room":room,"review_only":True,"live_enabled":False,"provider_calls":0,
        "requires":["durable unique conference claim","signed wait and status callbacks",
            "approved immutable hold asset serving","screened child reservation and acceptance",
            "verified exact conference SID and participants","bounded cancellation and terminal reconciliation"]}
