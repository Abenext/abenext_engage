"""CLI-only artifact inventory; never expose raw content to HTTP."""
import datetime as dt
import frappe
from abenext_engage.proof import test_gate,DT
from abenext_engage.provider_credentials import private_dir
from abenext_engage.e1_policy import attempt_lock
from abenext_engage.call_artifacts import exact_paths,protected_exists,read_private_json,metadata


def inventory():
    test_gate()
    with attempt_lock(private_dir()):
        rows=frappe.get_all(DT,fields=["name","status"],limit_page_length=2)
        if len(rows)>1:
            raise RuntimeError("Unexpected multiple attempts")
        if not rows:
            return {"attempt_present":False}
        row=rows[0]
        paths=exact_paths(private_dir(),row.name)
        present={role:protected_exists(path) for role,path in paths.items()}
        info=metadata(read_private_json(paths["evidence"])) if present["evidence"] else {}
        expiry=info.get("artifact_delete_by_utc")
        expired=dt.datetime.fromisoformat(expiry)<=dt.datetime.now(dt.timezone.utc) if expiry else None
        return {"attempt_present":True,"attempt":row.name,"files_present":present,
                "retention_review_due":expired,"artifact_metadata":info,
                "legacy_database_review_required":True,"automatic_deletion":False}


def purge_expired(confirmation=None):
    """Explicit isolated operator cleanup. Retain sanitized Call Log metrics."""
    test_gate()
    if confirmation!="AUTHORIZE_EXPIRED_E1_ARTIFACT_REMOVAL":
        raise ValueError("Explicit retention cleanup confirmation required")
    private=private_dir()
    with attempt_lock(private):
        rows=frappe.get_all(DT,fields=["name","status"],limit_page_length=2)
        if len(rows)!=1 or rows[0].status not in ("Completed","Failed"):
            raise RuntimeError("One terminal reconciled proof required")
        paths=exact_paths(private,rows[0].name)
        if not protected_exists(paths["evidence"]):
            return {"removed":0,"reason":"No protected expiry evidence; review any remaining tracks manually"}
        evidence=read_private_json(paths["evidence"])
        expiry=metadata(evidence).get("artifact_delete_by_utc")
        if not expiry or dt.datetime.fromisoformat(expiry)>dt.datetime.now(dt.timezone.utc):
            return {"removed":0,"reason":"Retention deadline not reached or unknown"}
        present=[path for path in paths.values() if protected_exists(path)]
        # Delete evidence last, so an interrupted cleanup can be retried.
        present.sort(key=lambda path:path==paths["evidence"])
        for path in present:
            path.unlink()
        return {"removed":len(present),"sanitized_metrics_retained":True}
