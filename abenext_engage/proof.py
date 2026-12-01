"""Internal E1 only. CLI, not whitelisted."""
import json
import subprocess
from pathlib import Path

import frappe

from abenext_engage.e1_policy import attempt_lock, evidence_status, test_allowed

DT = "ABX Engage Call Log"


def test_gate():
    if not test_allowed(frappe.conf.get("abenext_engage_e1_test"), frappe.get_installed_apps(), frappe.session.user):
        raise RuntimeError("E1 requires explicitly enabled isolated Frappe-only site and Administrator")


def verify():
    test_gate()
    for doctype in (DT, "ABX Engage Agent", "ABX Engage Voice Provider"):
        if not frappe.db.exists("DocType", doctype) or frappe.get_meta(doctype).permissions:
            raise RuntimeError("Missing or unexpected permissions: " + doctype)
    if not frappe.get_meta("ABX Engage Agent").has_field("provider_connection"):
        raise RuntimeError("Agent connection link schema missing")
    from abenext_engage.www.engage import get_context
    context = get_context(frappe._dict())
    for route, marker in (("engage", "Engage <span>Dashboard"),
                          ("engage_providers", 'id="provider-form"'),
                          ("engage_agents", 'id="agent-connection"'),
                          ("engage_studio", 'id="studio-agent"'),
                          ("engage_history", 'id="call-history"')):
        template = Path(frappe.get_app_path("abenext_engage", "www", route + ".html")).read_text()
        rendered = frappe.render_template(template, context)
        if marker not in rendered or "/assets/abenext_engage/engage.css" not in rendered:
            raise RuntimeError("Workspace render failed: " + route)
    return "E1 schema, gate and five templates verified; HTTP and live call acceptance pending"


def run():
    test_gate()
    private = Path(frappe.get_site_path("private")).resolve()
    config = private / "engage-e1.json"
    media = Path(frappe.get_app_path("abenext_engage")).parent / "media/proof.py"
    python = private / "engage-e1-venv/bin/python"
    with attempt_lock(private):
        if frappe.db.count(DT):
            raise RuntimeError("E1 attempt already exists; reconcile carrier outcome; no redial")
        subprocess.run([str(python), str(media), "--check", str(config)], check=True, timeout=15)
        doc = frappe.get_doc({"doctype": DT, "status": "Reserved"}).insert(ignore_permissions=True)
        frappe.db.commit()
        result = private / ("engage-e1-" + doc.name + ".json")
        try:
            subprocess.run([str(python), str(media), "--run", str(config), str(result)], check=True, timeout=300)
            evidence = json.loads(result.read_text())
            doc.provider_sid = evidence.get("call_sid")
            doc.carrier_status = evidence.get("carrier_status")
            doc.metrics_json = json.dumps(evidence, ensure_ascii=False, indent=2)
            doc.status = evidence_status(evidence)
        except BaseException:
            doc.status = "Uncertain"
            if result.is_file():
                doc.metrics_json = result.read_text()
            doc.save(ignore_permissions=True)
            frappe.db.commit()
            raise
        doc.save(ignore_permissions=True)
        frappe.db.commit()
        return {"attempt": doc.name, "status": doc.status, "carrier_status": doc.carrier_status, "evidence_file": result.name}


def preflight():
    """Check provider access without calling or reserving a call. CLI only."""
    test_gate()
    private = Path(frappe.get_site_path("private")).resolve()
    media = Path(frappe.get_app_path("abenext_engage")).parent / "media/proof.py"
    python = private / "engage-e1-venv/bin/python"
    with attempt_lock(private):
        output = subprocess.check_output(
            [str(python), str(media), "--preflight", str(private / "engage-e1.json")],
            text=True, timeout=60,
        )
        return json.loads(output)


def review():
    """Read technical metrics from the isolated proof record, never transcript or secrets."""
    test_gate()
    from abenext_engage.e1_review import summarize

    rows = frappe.get_all(DT, fields=["status", "metrics_json"], limit=2)
    if len(rows) > 1:
        raise RuntimeError("Unexpected multiple attempts; reconcile before proceeding")
    if not rows:
        return {"evidence_available": False, "owner_acceptance": "pending"}
    return summarize(rows[0].metrics_json)
