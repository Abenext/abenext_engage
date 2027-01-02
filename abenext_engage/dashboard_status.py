"""Read-only summary of what is actually set up on this site.

Local records only: no provider requests, credentials, phone numbers or licence
identifiers. A part that cannot be read is reported as unavailable, so the
workspace pages always open.
"""

def _safe(read,fallback):
    try:return read()
    except Exception:return fallback


def _voice():
    import frappe
    rows=frappe.get_all("ABX Engage Voice Provider",fields=["name","voice_provider","custom_provider"],order_by="modified desc",limit=50)
    if not rows:return {"name":"Not set up","state":"Add a voice provider","tone":"warning"}
    from abenext_engage.provider_credentials import path_for
    from abenext_engage import twilio_setup_api
    from abenext_engage import common_account_api
    stores=(twilio_setup_api.path_for,common_account_api.path_for,path_for)
    def saved(row):return any(store(row.name).is_file() for store in stores)
    ready=[r for r in rows if _safe(lambda:saved(r),False)]
    row=(ready or rows)[0]
    name=row.custom_provider if row.voice_provider=="Other" and row.custom_provider else row.voice_provider
    if len(rows)>1:name=f"{name} + {len(rows)-1} more"
    return {"name":name,"state":"Account saved","tone":"success"} if ready else {"name":name,"state":"Account details needed","tone":"warning"}


def _ai():
    from abenext_engage.agent_ai import configured
    rows=configured()
    if not rows:return {"name":"Not set up","state":"Configure an AI provider","tone":"warning"}
    row=next((r for r in rows if r.get("verified")),rows[0])
    name=row["provider"]+(f" + {len(rows)-1} more" if len(rows)>1 else "")
    return {"name":name,"state":"Access verified","tone":"success"} if row.get("verified") else {"name":name,"state":"Key saved, not verified","tone":"neutral"}


def _licence():
    from abenext_engage.engage_license_api import offline_state
    state=offline_state()
    if state.state=="active":return {"name":"Active","state":"Full access","tone":"success"}
    if state.state=="grace":return {"name":"Grace period","state":"Renewal due","tone":"warning"}
    if state.reason=="no_entitlement":return {"name":"Not activated","state":"Activation needed","tone":"warning"}
    return {"name":"Read-only","state":"Check licence","tone":"warning"}


def _live():
    from abenext_engage.live_operator_api import runtime_state
    return runtime_state().get("live_enabled") is True


def _recording():
    from abenext_engage.live_phone_api import load
    saved=load()
    return bool(saved and saved["settings"].get("recording"))


def _agents():
    import frappe
    return frappe.db.count("ABX Engage Agent")


def _business():
    from abenext_engage.business import load
    from abenext_engage.business_policy import filled
    return filled(load())


def summary():
    unavailable={"name":"Status unavailable","state":"Open Setup & Readiness","tone":"neutral"}
    voice,ai,licence=_safe(_voice,unavailable),_safe(_ai,unavailable),_safe(_licence,unavailable)
    live=_safe(_live,False)
    if licence["name"] in ("Not activated","Read-only"):badge={"text":"Licence: "+licence["name"].lower(),"url":"/engage_licensing","locked":True}
    elif "Not set up" in (voice["name"],ai["name"]):badge={"text":"Setup incomplete","url":"/engage_onboarding","locked":True}
    elif live:badge={"text":"Live calling on","url":"/engage_studio","locked":False}
    else:badge={"text":"Live calling off","url":"/engage_studio","locked":True}
    return {"voice":voice,"ai":ai,"licence":licence,"live":live,"badge":badge,
            "business":_safe(_business,True),"recording":_safe(_recording,False),"agents":_safe(_agents,None)}
