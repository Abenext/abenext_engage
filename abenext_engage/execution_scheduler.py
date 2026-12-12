"""Minute scheduler hook; disabled everywhere except explicitly enabled isolated sites."""
import frappe
from abenext_engage.execution_api import enabled,process_due


def tick():
    from abenext_engage.engage_license_api import offline_state
    if offline_state().state=="read_only":return
    # Internal follow-up creation is independently opt-in; simulation stays isolated.
    from abenext_engage.e2_api import auto_followups_tick
    result=auto_followups_tick()
    if result.get("created"):
        frappe.db.commit()
    from abenext_engage.execution_api import callbacks_enabled,process_callbacks
    if callbacks_enabled():
        try:
            process_callbacks()
        except RuntimeError as exc:
            if str(exc)!="Another E1 operation is active":raise
    # Never elevate privileges or enable a site automatically.
    if not enabled():
        return
    try:
        process_due()
    except RuntimeError as exc:
        if str(exc)!="Another E1 operation is active":
            raise
