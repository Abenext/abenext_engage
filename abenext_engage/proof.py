"""Internal E1 only. CLI, not whitelisted."""
import json
import subprocess
from pathlib import Path

import frappe

from abenext_engage.e1_policy import attempt_lock, evidence_status, test_allowed
from abenext_engage.e1_review import database_evidence
from abenext_engage.call_artifacts import read_private_json

DT = "ABX Engage Call Log"


def test_gate():
    if frappe.local.site.lower().rstrip(".") == "abenext.com" or not test_allowed(frappe.conf.get("abenext_engage_e1_test"), frappe.get_installed_apps(), frappe.session.user):
        raise RuntimeError("E1 requires explicitly enabled isolated Frappe-only site and Administrator")


def verify():
    test_gate()
    from abenext_engage.release_check import verify as verify_workspace
    return verify_workspace()


def run():
    return _run(False)


def incoming(confirmation=None):
    """One explicitly authorized incoming test, never available on mixed sites."""
    if confirmation != "AUTHORIZE_ISOLATED_INBOUND_TEST":
        raise RuntimeError("Explicit inbound authorization required")
    return _run(True)


def run_saved_agent(agent, direction, confirmation=None, expected_digest=None, authorization_expires=None):
    """CLI only; no dialing from the GUI. Same durable isolated attempt gate."""
    if direction not in ("inbound","outbound") or confirmation!="AUTHORIZE_SAVED_AGENT_ISOLATED_CALL":
        raise RuntimeError("Explicit direction and isolated call authorization required")
    return _run(direction=="inbound",agent=agent,expected_digest=expected_digest,authorization_expires=authorization_expires)

def preflight_saved_agent(agent, confirmation=None):
    """CLI only. Uses saved credentials without writing a plaintext config."""
    test_gate()
    if confirmation!="AUTHORIZE_SAVED_AGENT_ISOLATED_PREFLIGHT":
        raise RuntimeError("Explicit preflight authorization required")
    from abenext_engage.telephone_agent_setup import payload
    private=Path(frappe.get_site_path("private")).resolve()
    media=Path(frappe.get_app_path("abenext_engage")).parent/"media/proof.py"
    python=private/"engage-e1-venv/bin/python"
    with attempt_lock(private):
        output=subprocess.check_output([str(python),str(media),"--preflight","-"],input=json.dumps(payload(agent)),text=True,timeout=60,stderr=subprocess.DEVNULL)
        return json.loads(output)

def _run(inbound,agent=None,expected_digest=None,authorization_expires=None):
    test_gate()
    private = Path(frappe.get_site_path("private")).resolve()
    config = private / "engage-e1.json"
    media = Path(frappe.get_app_path("abenext_engage")).parent / "media/proof.py"
    python = private / "engage-e1-venv/bin/python"
    with attempt_lock(private):
        if frappe.db.count(DT):
            raise RuntimeError("E1 attempt already exists; reconcile carrier outcome; no redial")
        raw=None
        if agent is not None:
            from abenext_engage.telephone_agent_setup import payload
            saved=payload(agent)
            if expected_digest is not None:
                from abenext_engage.queued_call_policy import verify_authorization
                verify_authorization(saved,expected_digest,authorization_expires)
            if inbound and saved.get("inbound_authorized") is not True:
                raise RuntimeError("Separate inbound authorization required")
            raw=json.dumps(saved)
            config="-"
        subprocess.run([str(python), str(media), "--check", str(config)], input=raw, text=True, check=True, timeout=15)
        if inbound and agent is None:
            from abenext_engage.e1_policy import load_config
            if load_config(config).get("inbound_authorized") is not True:
                raise RuntimeError("Private inbound authorization required")
        doc = frappe.get_doc({"doctype": DT, "status": "Reserved"}).insert(ignore_permissions=True)
        frappe.db.commit()
        result = private / ("engage-e1-" + doc.name + ".json")
        try:
            subprocess.run([str(python), str(media), "--incoming" if inbound else "--run", str(config), str(result)], input=raw, text=True, check=True, timeout=300)
            evidence = read_private_json(result)
            doc.provider_sid = evidence.get("call_sid")
            doc.carrier_status = evidence.get("carrier_status")
            doc.metrics_json = json.dumps(database_evidence(evidence), ensure_ascii=False, indent=2)
            doc.status = evidence_status(evidence)
        except BaseException:
            doc.status = "Uncertain"
            try:
                doc.metrics_json = json.dumps(database_evidence(read_private_json(result)), ensure_ascii=False)
            except (OSError, ValueError, TypeError):
                doc.metrics_json = json.dumps({"error":True,"carrier_status":"unknown"})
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
