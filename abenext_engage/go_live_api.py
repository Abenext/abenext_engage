"""One place to see what is missing, and to turn calling on or off.

Every existing check stays in force: turning on goes through approve_route, and
the voice service still authorises each call by itself. Nothing here dials.
"""
import frappe
from abenext_engage.agent_api import require_admin
from abenext_engage.agent_policy import valid_id
from abenext_engage.gemini_setup import protected_post
from abenext_engage.provider_credentials import private_dir

RUNTIME="abenext_engage_live_runtime_enabled"
ACCEPTANCE="abenext_engage_live_owner_acceptance"
CALLBACKS="abenext_engage_live_callbacks_enabled"
PUBLIC_SEARCH="abenext_engage_live_public_search"


def _need(text,url=None):
    return {"text":text,"url":url}


def _agent_need(agent):
    """The first thing missing on the agent itself, in plain words."""
    doc=frappe.db.get_value("ABX Engage Agent",agent,["provider_connection","ai_provider"],as_dict=True)
    if not doc:return _need("Choose a saved agent.","/engage_agents")
    page="/engage_agent_setup?name="+agent
    if doc.ai_provider!="Google Gemini":return _need("Calls work with Google Gemini. Choose it as this agent's AI provider.",page)
    if not doc.provider_connection:return _need("Choose a voice provider for this agent.",page)
    if frappe.db.get_value("ABX Engage Voice Provider",doc.provider_connection,"voice_provider")!="Twilio":
        return _need("Calls work with Twilio. Choose a Twilio connection for this agent.",page)
    from abenext_engage.live_phone_api import route
    try:route(agent)
    except Exception:return _need("Save the Twilio account details and the Gemini key first.","/engage_providers")


def _snapshot_need(exc,settings):
    reason=str(exc)
    if reason=="Approved carrier consent voice required":
        return _need("This agent speaks Urdu. Your server administrator must first choose the voice that reads the consent message to callers.")
    if reason=="Save current live configuration first":
        return _need("The agent or its account was changed. Open Call settings and press Save once.")
    if reason=="Select an operator-approved Gemini text review model":
        return _need("The AI model for call summaries is not valid. Turn off the AI summary in Call settings, or ask your server administrator to correct it.")
    if reason=="Commitment drafts require separately authorized transcript and summary consent":
        return _need("Turn on the transcript and the AI summary in Call settings; this site drafts follow-ups from them.")
    if reason=="Reviewed live knowledge exceeds context capacity":
        return _need("The Knowledge Base is too long for a phone call. Shorten or archive some entries, or turn off the Knowledge Base in Call settings.")
    if reason=="No enabled direction":return _need("Allow incoming or outgoing calls in Call settings.")
    return _need("The saved setup could not be confirmed. Save Call settings again.")


def _followups():
    from abenext_engage.unanswered_followups import plan
    flag=frappe.conf.get(CALLBACKS)
    from abenext_engage.calling_hours import SETTING,hours
    start,end=hours(frappe.conf.get(SETTING))
    from abenext_engage.auto_callbacks import SETTING as AUTO
    auto=frappe.conf.get(AUTO)
    return {"calls":type(flag) is int and flag==1,"auto":type(auto) is int and auto==1,"unanswered":plan(),"start":start,"end":end}


def _opening(agent,route=None):
    """The owner's welcome and menu, and what callers will hear."""
    from abenext_engage.call_opening import SETTING,saved,preview
    from abenext_engage.agent_policy import valid_id
    out={k:v for k,v in saved(frappe.conf.get(SETTING)).items() if k!="spoken"}
    flag=frappe.conf.get("abenext_engage_live_knowledge_enabled")
    out["knowledge"]=type(flag) is int and flag==1
    out["knowledge_ready"]=frappe.db.count("ABX Engage Knowledge",{"status":["in",["Ready","Ready for Preview"]]})
    if route:out["heard"]={k:preview(route,k) for k in ("incoming","outgoing") if route["settings"][k]}
    return out


def _state(agent):
    from abenext_engage.engage_license_api import offline_state,_v2_load
    from abenext_engage.live_admission import stopped
    from abenext_engage.live_call_ledger import Ledger
    from abenext_engage.live_operator_api import runtime_state
    from abenext_engage.live_phone_api import load
    from abenext_engage.live_route_source import snapshot,flag
    from abenext_engage.live_runtime_api import local_health
    out={"on":False,"starting":False,"changed":False,"digest":None,"needs":[],"agent_need":None,"incoming_url":None,"outgoing":False,"problem":"","stale":False,"opening":_opening(agent),"followups":_followups()}
    out["agent_need"]=_agent_need(agent)
    saved=None
    try:saved=load()
    except Exception:out["needs"].append(_need("Saved call settings could not be read. Contact your server administrator."))
    if out["agent_need"]:out["needs"].append(out["agent_need"])
    elif not saved:out["needs"].append(_need("Save Call settings first."))
    elif saved["agent"]!=agent:out["needs"].append(_need("Calling is already set up for another agent on this site."))
    if offline_state().state not in ("active","grace"):out["needs"].append(_need("Activate your licence.","/engage_licensing"))
    if stopped(private_dir()):out["needs"].append(_need("Calling was stopped with Emergency stop. Your server administrator must clear it."))
    health=local_health()
    if not (health["service_reachable"] and health["mode"]=="production"):out["needs"].append(_need("The voice service is not running. Your server administrator starts it once."))
    elif not health["version_match"]:out["needs"].append(_need("The voice service needs a restart after the update. Ask your server administrator."))
    else:
        from abenext_engage.public_path import cached,TEXT
        blocked=cached(str(frappe.local.site))
        if blocked:out["needs"].append(_need(TEXT[blocked]))
    if out["agent_need"] or not saved or saved["agent"]!=agent:return out
    settings=saved["settings"]
    from abenext_engage.live_phone_api import stale
    try:out["stale"]=stale(agent)
    except Exception:pass
    out["outgoing"]=settings["outgoing"]
    if settings["incoming"]:out["incoming_url"]="https://"+str(frappe.local.site)+"/engage-live/incoming"
    try:_site,route,acceptance=snapshot()
    except Exception as exc:
        out["needs"].append(_snapshot_need(exc,settings));return out
    out["digest"]=route["digest"]
    if route.get("opening") is not None:out["opening"]=_opening(agent,route)
    out["company"]=route.get("company_name") or ""
    from abenext_engage.spoken_urdu import gender
    out["voice"]=route["voice"]+" ("+gender(route["voice"])+")"
    if offline_state().state in ("active","grace"):
        features=set(_v2_load(secret=False)["entitlement"]["payload"]["features"])
        for direction in ("incoming","outgoing"):
            if settings[direction] and "engage.calls_"+direction not in features:
                out["needs"].append(_need("Your plan does not include "+direction+" calls.","/engage_licensing"))
    if flag(RUNTIME):
        if frappe.conf.get(ACCEPTANCE)==acceptance:
            runtime=runtime_state()
            out["on"]=not out["needs"] and runtime.get("live_enabled") is True
            out["starting"]=not out["needs"] and not out["on"]
            last=runtime.get("problem")
            if isinstance(last,dict):
                from abenext_engage.call_problems import text
                out["problem"]=text(last.get("code"))
        else:out["changed"]=True
    if not out["on"] and not out["starting"] and Ledger(private_dir()).active_calls():
        out["needs"].append(_need("An earlier call has not been confirmed as finished. Check Call History.","/engage_history"))
    return out


@frappe.whitelist(methods=["GET"])
def status(agent):
    require_admin()
    if not valid_id(agent):frappe.throw("Choose a saved agent")
    return _state(agent)


@frappe.whitelist(methods=["POST"])
def save_followups(calls=False,unanswered=None,start=None,end=None,auto=False):
    """Follow-up choices in Call settings. A changed call choice needs calling turned on again."""
    require_admin()
    from abenext_engage.unanswered_followups import SETTING
    from abenext_engage.unanswered_policy import CHOICES
    from abenext_engage import calling_hours
    if (not protected_post() or type(calls) is not bool or type(auto) is not bool or unanswered not in CHOICES or type(start) is not int or type(end) is not int
            or not calling_hours.EARLIEST<=start<=calling_hours.LATEST or not calling_hours.EARLIEST<=end<=calling_hours.LATEST):
        frappe.throw("Choose the follow-up settings",frappe.PermissionError)
    from abenext_engage.auto_callbacks import SETTING as AUTO
    auto=auto and calls
    if calls and frappe.conf.get(PUBLIC_SEARCH):
        return {"saved":False,"reason":"Automatic follow-up calls cannot be used together with public search.",**_followups()}
    if end<=start:return {"saved":False,"reason":"The end of working hours must be after the start.",**_followups()}
    from abenext_engage.engage_license_api import require_writable
    from abenext_engage.e1_policy import attempt_lock
    from frappe.installer import update_site_config
    with attempt_lock(private_dir()):
        require_writable()
        old=_followups()
        if old["calls"]!=calls:update_site_config(CALLBACKS,int(calls))
        if old["auto"]!=auto:update_site_config(AUTO,int(auto))
        if old["unanswered"]!=unanswered:update_site_config(SETTING,unanswered)
        if (old["start"],old["end"])!=(start,end):update_site_config(calling_hours.SETTING,str(start)+"-"+str(end))
        rule="ABX Engage Automation Rule"
        if calls and not frappe.db.exists(rule,{"action_type":"Callback","status":"Draft"}):
            frappe.get_doc({"doctype":rule,"rule_name":"Call back, up to 3 tries","action_type":"Callback",
                "lead_minutes":0,"max_retries":2,"retry_minutes":120,"status":"Draft"}).insert(ignore_permissions=True)
        frappe.db.commit()
    return {"saved":True,**_followups()}


@frappe.whitelist(methods=["POST"])
def save_opening(agent,values,knowledge=False):
    """Welcome, menu and Knowledge Base use. A change needs calling turned on again."""
    require_admin()
    if not protected_post() or not valid_id(agent) or type(knowledge) is not bool:
        frappe.throw("Protected request required",frappe.PermissionError)
    from abenext_engage import call_opening as rules
    from abenext_engage.e1_policy import attempt_lock
    from abenext_engage.engage_license_api import require_writable
    from frappe.installer import update_site_config
    require_writable()
    try:new=rules.validate(values)
    except ValueError as exc:return {"saved":False,"reason":str(exc)}
    old=rules.saved(frappe.conf.get(rules.SETTING))
    note=""
    if frappe.db.get_value("ABX Engage Agent",agent,"language")!="English":
        # The carrier's voice reads Devanagari: prepare Urdu text once, when it is saved.
        new["spoken"]={k:v for k,v in old["spoken"].items() if k in rules.texts(new)}
        waiting=list(dict.fromkeys(x for x in rules.texts(new) if x not in new["spoken"] and not rules.hindi_script(x)))
        if waiting:
            from abenext_engage.spoken_text import prepare
            try:new["spoken"].update(zip(waiting,prepare(agent,waiting)))
            except Exception:
                if any(rules.urdu_script(x) for x in waiting):
                    return {"saved":False,"reason":"The Urdu text could not be prepared for the phone voice. Check the Gemini key, or write this text in Roman Urdu, then save again."}
                note="Saved. The phone voice will read your Roman Urdu as written; listen to it on a test call."
    with attempt_lock(private_dir()):
        if new!=old:update_site_config(rules.SETTING,new)
        flag="abenext_engage_live_knowledge_enabled"
        if (frappe.conf.get(flag)==1)!=knowledge:update_site_config(flag,int(knowledge))
    return {"saved":True,"reason":note,"opening":_opening(agent)}


@frappe.whitelist(methods=["POST"])
def refresh(agent):
    """Fit the saved call settings to a changed agent. Calling is not turned on here."""
    require_admin()
    if not protected_post() or not valid_id(agent):
        frappe.throw("Protected request required",frappe.PermissionError)
    from abenext_engage.engage_license_api import require_writable
    from abenext_engage.live_phone_api import refit
    require_writable()
    done=refit(agent)
    return {**_state(agent),"done":done}


@frappe.whitelist(methods=["POST"])
def turn_on(agent,digest,accepted=False):
    require_admin()
    if not protected_post() or accepted is not True or not valid_id(agent):
        frappe.throw("Confirm the call settings and charges first",frappe.PermissionError)
    before=_state(agent)
    if before["needs"] or not digest or before["digest"]!=digest:
        return {**before,"done":False}
    from abenext_engage.engage_license_api import approve_route
    done=approve_route(agent,digest,"APPROVE_SIGNED_CENTRAL_ROUTE",consent_accepted=True,charges_accepted=True)["approved"]
    return {**_state(agent),"done":done}


@frappe.whitelist(methods=["POST"])
def turn_off(agent):
    """Stops new calls. Unlike Emergency stop, it can be turned on again here."""
    require_admin()
    if not protected_post() or not valid_id(agent):
        frappe.throw("Protected request required",frappe.PermissionError)
    from abenext_engage.e1_policy import attempt_lock
    from frappe.installer import update_site_config
    with attempt_lock(private_dir()):
        update_site_config(RUNTIME,0)
    return {**_state(agent),"done":True}
