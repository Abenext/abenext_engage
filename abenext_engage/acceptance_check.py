"""CLI direct service and route denial probes; no HTTP or provider request."""
import importlib
import inspect
from pathlib import Path
import frappe
from abenext_engage.integration_check import guard
from abenext_engage.e2_api import require_admin
from abenext_engage.acceptance_policy import endpoints
from abenext_engage.e6_policy import ROUTES
from abenext_engage.release_check import verify


def run(confirmation=None,nonadmin_user=None):
    require_admin()
    guard(frappe.local.site,frappe.get_installed_apps(),frappe.session.user,
          frappe.conf.get("abenext_engage_e1_test"),confirmation)
    structural=verify()
    targets=[]
    for module,method,verb in endpoints(Path(frappe.get_app_path("abenext_engage"))):
        fn=getattr(importlib.import_module("abenext_engage."+module),method)
        kwargs={k:None for k,p in inspect.signature(fn).parameters.items()
                if p.default is inspect.Parameter.empty and p.kind in (p.POSITIONAL_OR_KEYWORD,p.KEYWORD_ONLY)}
        targets.append((module+"."+method,fn,kwargs))
    routes=[(route,importlib.import_module("abenext_engage.www."+route).get_context) for route,_ in ROUTES]
    users=["Guest"]
    if nonadmin_user:
        if nonadmin_user in ("Guest","Administrator") or not frappe.db.exists("User",nonadmin_user):
            raise ValueError("Existing non-admin test user required")
        users.append(nonadmin_user)
    results={}
    try:
        for user in users:
            frappe.set_user(user)
            count=0
            for label,fn,kwargs in targets:
                try:
                    fn(**kwargs)
                except frappe.PermissionError:
                    count+=1
                    continue
                raise RuntimeError("Unexpected service access: "+label)
            route_count=0
            for route,fn in routes:
                try:
                    fn(frappe._dict())
                except frappe.Redirect:
                    if user!="Guest":
                        raise RuntimeError("Unexpected non-admin redirect")
                    route_count+=1
                    continue
                except frappe.PermissionError:
                    route_count+=1
                    continue
                raise RuntimeError("Unexpected route access: "+route)
            results["guest" if user=="Guest" else "nonadmin"]={"services_denied":count,"routes_denied":route_count}
    finally:
        frappe.set_user("Administrator")
        frappe.db.rollback()
    return {"structural":structural,"direct_denial":results,"http_csrf":"pending",
            "tenant_isolation":"pending","commercial_release":False}
