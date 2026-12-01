"""CLI-only structural verification; no writes, provider access, or real acceptance."""
import json
from pathlib import Path
import frappe
from abenext_engage.e2_api import require_admin
from abenext_engage.e6_policy import DOCTYPES, ROUTES


def verify():
    require_admin()
    app=Path(frappe.get_app_path("abenext_engage"))
    source_schemas={}
    for path in (app/"abx_engage"/"doctype").glob("*/*.json"):
        schema=json.loads(path.read_text())
        if schema.get("doctype")=="DocType":
            source_schemas[schema["name"]]=schema
    if set(source_schemas)!=set(DOCTYPES):
        raise RuntimeError("Source schema inventory mismatch")
    for name in DOCTYPES:
        if not frappe.db.exists("DocType",name):
            raise RuntimeError("Missing schema: "+name)
        meta=frappe.get_meta(name)
        if meta.permissions:
            raise RuntimeError("Unexpected permissions: "+name)
        for field in source_schemas[name]["fields"]:
            actual=meta.get_field(field["fieldname"])
            if not actual or actual.fieldtype!=field["fieldtype"]:
                raise RuntimeError("Missing or changed field: "+name+"."+field["fieldname"])
    for route,marker in ROUTES:
        template=(app/"www"/(route+".html")).read_text()
        rendered=frappe.render_template(template,frappe._dict(test_enabled=False,attempts=[]))
        if marker not in rendered or "/assets/abenext_engage/engage.css" not in rendered or rendered.count('aria-current="page"')!=1:
            raise RuntimeError("Workspace render failed: "+route)
    return {"schema_count":len(DOCTYPES),"template_count":len(ROUTES),"structural_check":"passed",
            "http_permission_test":"pending","live_acceptance":"pending","commercial_release":False}
