"""Normalize legacy knowledge status for production workspaces."""
import frappe

def execute():
    if not frappe.db.table_exists("ABX Engage Knowledge"):
        return
    frappe.db.sql(
        "UPDATE `tabABX Engage Knowledge` SET status=%s WHERE status=%s",
        ("Ready", "Ready for Preview"),
    )
