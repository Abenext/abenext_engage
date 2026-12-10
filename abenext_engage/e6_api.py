"""Administrator-only non-secret preferences and read-only schema readiness."""
import json
import frappe
from abenext_engage import __version__
from abenext_engage.e2_api import require_admin
from abenext_engage.acceptance_policy import phases
from abenext_engage.testing_matrix import milestones
from abenext_engage.e6_policy import SETTINGS_FIELDS, DEFAULTS, DOCTYPES, ROUTES, validate_settings

DT="ABX Engage Settings"


def require_settings():
    require_admin()
    if not frappe.db.exists("DocType",DT):
        frappe.throw("Settings schema unavailable; complete targeted upgrade")


def public_settings(doc):
    return validate_settings({key:doc.get(key) or DEFAULTS[key] for key in SETTINGS_FIELDS})


@frappe.whitelist(methods=["GET"])
def get_settings():
    require_settings()
    return public_settings(frappe.get_single(DT))


@frappe.whitelist(methods=["POST"])
def save_settings(values):
    require_settings()
    try:
        if isinstance(values,str):
            values=json.loads(values)
        if isinstance(values,dict):
            current=public_settings(frappe.get_single(DT))
            values={**{k:current[k] for k in DEFAULTS if k.startswith("company_") or k=="support_email"},**values}
        clean=validate_settings(values)
    except (ValueError,TypeError) as exc:
        frappe.throw(str(exc))
    doc=frappe.get_single(DT)
    doc.update(clean)
    doc.save(ignore_permissions=True)
    return public_settings(doc)


@frappe.whitelist(methods=["GET"])
def readiness():
    require_admin()
    checks=[]
    for doctype in DOCTYPES:
        exists=bool(frappe.db.exists("DocType",doctype))
        restricted=not bool(frappe.get_meta(doctype).permissions) if exists else False
        checks.append({"doctype":doctype,"installed":exists,"empty_permissions":restricted})
    from abenext_engage.install_setup import status as encryption_status, runtime_health, preview_status, media_plan_status
    from abenext_engage.live_runtime_api import local_health
    from abenext_engage.live_operator_api import runtime_state
    from abenext_engage.engage_license_api import config, load_auth
    runtime=runtime_health()
    media=local_health()
    state=runtime_state()
    trust_configured=False
    credentials_saved=False
    try:
        config()
        trust_configured=True
        load_auth()
        credentials_saved=True
    except Exception:
        pass
    live=bool(media.get("version_match") and media.get("live_enabled") and state.get("live_enabled") is True)
    central=live and state.get("authorization_mode")=="central"
    from abenext_engage.e6_policy import asset_revision
    return {"version":__version__,"asset_revision":asset_revision(),"installation":encryption_status(),"schemas":checks,"route_count":len(ROUTES),
            "commercial_enabled":False,"live_call_accepted":False,
            "customer_onboarding_enabled":False,"runtime_present":runtime["runtime_present"],
            "runtime_health":runtime,"media_health":{**media,"deployment_plan_prepared":media_plan_status()},"preview_configured":preview_status(),
            "authorization":{"live_enabled":live,"dispatch_available":live and state.get("dispatch_available") is True,
                             "mode":state.get("authorization_mode") if live else None,
                             "central_grant_active":central,"stop_requested":state.get("stop_requested") is True},
            "licensing":{"trust_configured":trust_configured,"credentials_saved":credentials_saved},
            "phase_checks":phases(),"milestones":milestones(),"mode":"Administrator setup"}


@frappe.whitelist(methods=["POST"])
def configure_preview(confirmation=None):
    require_settings()
    from abenext_engage.gemini_setup import protected_post
    from abenext_engage.install_setup import enable_client_preview
    if not protected_post() or confirmation!="AUTHORIZED_ENGAGE_CLIENT_PREVIEW":
        frappe.throw("Protected preview setup required",frappe.PermissionError)
    # Fixed list only. No package installation, keys, live calls, or licensing changes.
    return enable_client_preview(confirmation)


@frappe.whitelist(methods=["GET"])
def check_updates():
    """Public release discovery only; no checkout or provider requests."""
    require_admin()
    from abenext_engage.e6_policy import release_summary
    import urllib.request
    import urllib.error

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):
            return None

    key="abenext_engage:published_release:v1"
    try:
        cached=frappe.cache.get_value(key)
        if cached is None:
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
            req=urllib.request.Request("https://api.github.com/repos/Abenext/abenext_engage/releases/latest",
                headers={"Accept":"application/vnd.github+json","User-Agent":"Abenext-Engage-Release-Check"})
            try:
                with opener.open(req,timeout=5) as response:
                    raw=response.read(262145)
                    if response.status!=200 or len(raw)>262144:
                        raise ValueError("Invalid release response")
                cached={"payload":json.loads(raw)}
            except urllib.error.HTTPError as exc:
                if exc.code!=404:
                    raise
                cached={"no_release":True}
            if not cached.get("no_release"):
                release_summary(cached["payload"],__version__)
            frappe.cache.set_value(key,cached,expires_in_sec=300)
        if cached.get("no_release"):
            return {"installed_version":__version__,"state":"no_release","automatic_install":False}
        return release_summary(cached["payload"],__version__)
    except Exception:
        return {"installed_version":__version__,"state":"unavailable","automatic_install":False}
