"""Minute scheduler hook: automatic follow-ups and approved callbacks."""
import frappe

SEEN="engage-follow-ups-checked"


def tick():
    from abenext_engage.engage_license_api import offline_state
    if offline_state().state=="read_only":return
    frappe.cache.set_value(SEEN,frappe.utils.now(),expires_in_sec=86400)
    # Both parts are opt-in for each site and never enable themselves.
    from abenext_engage.e2_api import auto_followups_tick
    result=auto_followups_tick()
    if result.get("created"):
        frappe.db.commit()
    from abenext_engage.unanswered_followups import tick as unanswered_tick
    unanswered_tick()
    from abenext_engage.execution_api import callbacks_enabled,process_callbacks
    if callbacks_enabled():
        try:
            from abenext_engage.auto_callbacks import approve_due
            approve_due()
            process_callbacks()
        except RuntimeError as exc:
            if str(exc)!="Another E1 operation is active":raise
