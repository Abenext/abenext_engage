"""Pure offline transfer review helpers. No dispatch, live evidence or authorization."""
from dataclasses import dataclass, replace
from abenext_engage.transfer_draft_policy import validate

@dataclass(frozen=True)
class PlaybackReview:
    stage: str = "waiting"
    marker: str = ""

def playback_review(state,event,marker=""):
    """Model Twilio mark/clear behavior; inputs are synthetic, not carrier proof."""
    if not isinstance(state,PlaybackReview):
        raise ValueError("Review state required")
    if event=="queued" and state.stage=="waiting" and isinstance(marker,str) and 0<len(marker)<=64:
        return PlaybackReview("queued",marker)
    if event in ("clear","interrupted","timeout","error") and state.stage=="queued":
        return PlaybackReview("cancelled",state.marker)
    if event=="mark" and state.stage=="queued" and marker==state.marker:
        return PlaybackReview("review_complete",marker)
    return state

def preview_groups(settings,*,round_robin_index=0,remaining_seconds=0,leg_limit=0):
    """Return ordered row indices for review, never actual dial addresses.

    Reserve the documented five-second Dial timeout buffer per group.
    This is an estimate; runtime must independently enforce total duration
    and provider leg limits, and must not use this result as authorization.
    """
    s=validate(settings)
    for v in (round_robin_index,remaining_seconds,leg_limit):
        if type(v) is not int or v<0:
            raise ValueError("Nonnegative review limits required")
    n=len(s["destinations"])
    if not s["enabled"] or not n or not leg_limit:
        return ()
    order=tuple(range(n))
    if s["strategy"]=="round_robin":
        offset=round_robin_index%n
        order=order[offset:]+order[:offset]
    cost=s["ring_timeout"]+5
    if remaining_seconds<cost:
        return ()
    if s["strategy"]=="simultaneous":
        return (order,) if n<=leg_limit else ()
    return tuple((i,) for i in order[:min(leg_limit,remaining_seconds//cost)])

@dataclass(frozen=True)
class HandoverReview:
    stage: str = "ready"
    attempts: int = 0
    history: tuple = ()
    callback_requested: bool = False

def preview_outcome(state,event):
    """Preview transitions and sanitized status-only history, never persist PII."""
    if not isinstance(state,HandoverReview):
        raise ValueError("Review state required")
    if event=="ringing" and state.stage=="ready" and state.attempts<10:
        return replace(state,stage="ringing",attempts=state.attempts+1,history=state.history+("ringing",))
    if state.stage=="ringing" and event in ("busy","no_answer","failed"):
        return replace(state,stage="ready",history=state.history+(event,))
    if state.stage=="ringing" and event=="human_confirmed":
        return replace(state,stage="human",history=state.history+(event,))
    if state.stage=="ready" and event=="destinations_exhausted":
        return replace(state,stage="callback_offer",history=state.history+(event,))
    if state.stage=="callback_offer" and event in ("callback_accepted","callback_declined"):
        return replace(state,stage="finished",callback_requested=event=="callback_accepted",history=state.history+(event,))
    if state.stage in ("ready","ringing","callback_offer") and event=="stop":
        return replace(state,stage="finished",history=state.history+("stop",))
    raise ValueError("Invalid review transition")

def preview_handover_metadata(state,reason):
    """Status-only preview, intentionally excludes transcript and phone number."""
    if not isinstance(state,HandoverReview) or reason not in ("human_requested","unrecognized","no_answer","complex_query"):
        raise ValueError("Known review reason required")
    return {"reason":reason,"attempt_count":state.attempts,"events":list(state.history),
            "callback_requested":state.callback_requested,"review_only":True}
