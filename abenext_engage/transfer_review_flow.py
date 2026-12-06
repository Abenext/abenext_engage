"""Offline review model for announcement-before-handover; never authorizes calls.

No network, media, provider, Frappe, persistence or live runtime integration.
The event labels describe proposed behavior, not authenticated carrier evidence.
"""
from dataclasses import dataclass
from abenext_engage.transfer_draft_policy import validate

ANNOUNCEMENTS={
    "human_requested":"جی ضرور، میں آپ کی کال اپنے نمائندے کو منتقل کر رہا ہوں۔",
    "unrecognized":"معذرت، میں آپ کی بات ٹھیک سے سمجھ نہیں سکا۔ میں آپ کی کال اپنے نمائندے کو منتقل کر رہا ہوں۔",
    "no_answer":"جی، اس معاملے میں ہمارا نمائندہ آپ کی بہتر رہنمائی کر سکے گا۔ میں آپ کی کال منتقل کر رہا ہوں۔",
    "complex_query":"اس معاملے میں ہمارا نمائندہ آپ کی بہتر مدد کر سکے گا۔ میں آپ کی کال منتقل کر رہا ہوں۔",
}
UNAVAILABLE="معذرت، فی الحال ہمارے نمائندے دستیاب نہیں ہیں۔ کیا ہم آپ کو واپس کال کر سکتے ہیں؟"

@dataclass(frozen=True)
class ReviewState:
    stage: str = "conversation"
    failed_attempts: int = 0
    reason: str = ""

def review_turn(settings,state,event):
    """Classify an already evaluated turn for UI/design review only."""
    settings=validate(settings)
    if not isinstance(state,ReviewState) or state.stage!="conversation":
        raise ValueError("Conversation review stage required")
    if event not in ("understood","human_requested","unrecognized","no_answer","complex_query"):
        raise ValueError("Unknown review event")
    if event=="understood":
        return ReviewState(),{"action":"continue"}
    if not settings["enabled"] or event not in settings["triggers"]:
        return ReviewState(),{"action":"continue","handover_available":False}
    count=state.failed_attempts+1 if event=="unrecognized" else 0
    if event=="unrecognized" and count<settings["failed_attempts"]:
        return ReviewState(failed_attempts=count),{"action":"clarify","text":"معذرت، کیا آپ اپنی بات دوبارہ بتا سکتے ہیں؟"}
    return ReviewState("announcement",count,event),{"action":"preview_announcement","text":ANNOUNCEMENTS[event]}

def review_announcement(state, outcome):
    """Illustrate required sequencing, not a real playback confirmation."""
    if not isinstance(state,ReviewState) or state.stage!="announcement" or state.reason not in ANNOUNCEMENTS:
        raise ValueError("Announcement review stage required")
    if outcome=="completed":
        return ReviewState("handover_review",state.failed_attempts,state.reason),{"action":"handover_requires_authorized_runtime"}
    if outcome in ("interrupted","failed"):
        return ReviewState(),{"action":"continue","handover_available":False}
    raise ValueError("Unknown announcement outcome")

def review_result(state,outcome):
    """Preview caller-facing outcomes without routing or saving private data."""
    if not isinstance(state,ReviewState) or state.stage!="handover_review":
        raise ValueError("Handover review stage required")
    if outcome=="representative_answered":
        return ReviewState("human_review",state.failed_attempts,state.reason),{"action":"preview_ai_exit"}
    if outcome in ("busy","no_answer","failed"):
        return ReviewState(),{"action":"preview_unavailable","text":UNAVAILABLE,"callback_requires_request":True}
    raise ValueError("Unknown handover outcome")
