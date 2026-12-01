"""Minute scheduler hook; disabled everywhere except explicitly enabled isolated sites."""
import frappe
from abenext_engage.execution_api import enabled,process_due


def tick():
    # Never elevate privileges or enable a site automatically.
    if not enabled():
        return
    try:
        process_due()
    except RuntimeError as exc:
        if str(exc)!="Another E1 operation is active":
            raise
