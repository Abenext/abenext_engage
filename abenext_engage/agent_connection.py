"""Resolve a saved connection preference; no runtime routing."""
import frappe
from abenext_engage.agent_policy import valid_id

DT = "ABX Engage Voice Provider"
LABELS = ("voice_country", "custom_country", "voice_provider", "custom_provider")


def resolve_connection(name, values):
    if name is None or name == "":
        return {**values, "provider_connection": ""}
    if not valid_id(name):
        raise ValueError("Invalid connection draft ID")
    if not frappe.db.exists("DocType", DT):
        raise ValueError("Provider schema not installed")
    row = frappe.db.get_value(DT, name, ["status", *LABELS], as_dict=True)
    if not row or row.get("status") != "Draft":
        raise ValueError("Select an existing provider draft")
    return {**values, **{key: row.get(key) or "" for key in LABELS},
            "provider_connection": name}
