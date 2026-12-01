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
