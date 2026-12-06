"""Bounded internal handover draft. No provider, recipient or delivery action."""
from abenext_engage.transfer_draft_policy import TRIGGERS

LABELS={"human_requested":"Caller requested a representative",
        "unrecognized":"Repeated clarification was unsuccessful",
        "no_answer":"Assistant could not answer",
        "complex_query":"Human review requested for a complex query"}

def draft(reason,verified_summary=None,*,summary_authorized=False):
    """A status-only handover note by default.

    Optional existing summary is a human-review draft, never an instruction
    or verified fact. A trusted runtime must independently confirm scope for
    disclosure to the intended recipient before providing it. Do not include
    raw transcript, caller identity or provider identifiers by default.
    """
    if reason not in TRIGGERS or type(summary_authorized) is not bool:
        raise ValueError("Known reason and explicit scope required")
    result={"reason":reason,"note":LABELS[reason],"summary":None,"requires_review":True}
    if verified_summary is not None:
        if not summary_authorized:
            raise PermissionError("Summary disclosure not authorized")
        if (not isinstance(verified_summary,str) or not 1<=len(verified_summary.strip())<=1000
                or any(ord(c)<32 and c not in "\n\t" for c in verified_summary)):
            raise ValueError("Invalid bounded summary draft")
        result["summary"]=verified_summary.strip()
    return result
