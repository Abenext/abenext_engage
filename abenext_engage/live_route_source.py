"""Local Frappe-side source for production runtime; no whitelisted secrets.

Central signed-grant authorization remains the default. Explicit bounded local
owner authorization is separate and restricted to abenext.com.
"""
import hashlib
import json
import frappe
from abenext_engage.agent_api import require_admin
from abenext_engage.live_authorization_policy import canonical
from abenext_engage.live_runtime_policy import site_name
from abenext_engage.live_phone_api import load
from abenext_engage.engage_license_api import binding
from abenext_engage.common_voice_api import selected
from abenext_engage.provider_credentials import private_dir
from abenext_engage.live_admission import stopped
from abenext_engage import live_local_authority as local
from abenext_engage.live_artifact_crypto import load_key
from abenext_engage import twilio_setup_api,gemini_setup
from abenext_engage.spoken_urdu import voice_for

def flag(name):
    value=frappe.conf.get(name)
    return type(value) is int and value==1

def snapshot():
    require_admin()
    saved=load()
    if not saved:raise PermissionError("Saved live configuration required")
    agent=saved["agent"]
    site,digest,settings=binding(agent)
    site_name(site)
    if not (settings["incoming"] or settings["outgoing"]):raise PermissionError("No enabled direction")
    doc,ai=selected(agent)
    carrier=twilio_setup_api.load(doc.get("provider_connection"))
    mode=local.authority(frappe.conf.get("abenext_engage_live_authority"))
    # The first local test uses English carrier disclosure, not a guessed Urdu TTS voice.
    # The owner must confirm that the one approved recipient understands English.
    consent_audio=None
    from abenext_engage.gemini_telephone_session import MAX_LOCAL_SECONDS
    extended=(mode==local.MODE and settings["max_seconds"]>MAX_LOCAL_SECONDS)
    if mode==local.MODE:
        base_audio=frappe.conf.get("abenext_engage_live_urdu_consent_file")
        candidate=base_audio
        if extended:
            candidate=frappe.conf.get("abenext_engage_live_extended_consent_file")
            if (not flag("abenext_engage_live_extended_consent_confirmed")
                    or not candidate or candidate==base_audio or doc.language!="Urdu"):
                raise PermissionError("Extended provider-retention disclosure and owner approval required")
        if candidate is not None:
            from abenext_engage.live_urdu_consent import checked_file
            if doc.language!="Urdu" or any(settings[k] for k in ("recording","transcript","automatic_summary")):
                raise ValueError("Urdu standalone AI-only consent required")
            consent_audio=checked_file(frappe.get_site_path("public","files"),candidate)
    consent_language=("Urdu" if consent_audio else "English") if mode==local.MODE else doc.language
    voice="" if mode==local.MODE else frappe.conf.get("abenext_engage_live_consent_tts_voice") or ("" if consent_language=="English" else voice_for(ai["ai_voice"]))
    if not consent_audio and consent_language!="English" and (not isinstance(voice,str) or not voice or len(voice)>100):
        raise ValueError("Approved carrier consent voice required")
    model=None
    if settings["automatic_summary"]:
        from abenext_engage.gemini_review_policy import review_model,MODELS
        model=review_model(frappe.conf.get("abenext_engage_gemini_review_model") or MODELS[0])
    route={"agent":agent,"revision":saved["revision"],"digest":digest,"settings":settings,
           "public_origin":"https://"+site,"account_sid":carrier["sid"],"auth_token":carrier["token"],
           "calling_number":carrier["calling_number"],"ai_key":gemini_setup.load(),"model":ai["ai_model"],
           "voice":ai["ai_voice"],"language":doc.language,"greeting":doc.greeting or "",
           "instructions":doc.instructions or "","consent_tts_voice":voice,"summary_model":model}
    from abenext_engage.e6_api import company_name
    company=company_name() if mode!=local.MODE else ""
    if company:
        # Callers hear this name, so a change needs calling turned on again.
        route["company_name"]=company
        route["digest"]=hashlib.sha256(canonical({"base_digest":route["digest"],"company_name":company})).hexdigest()
    opening=None
    if mode!=local.MODE:
        from abenext_engage.call_opening import SETTING,saved as saved_opening
        opening=saved_opening(frappe.conf.get(SETTING))
        # Callers hear this and the menu steers the AI, so a change needs calling turned on again.
        opening_digest=hashlib.sha256(canonical(opening)).hexdigest()
        route["opening"]=opening
        route["digest"]=hashlib.sha256(canonical({"base_digest":route["digest"],"opening":opening_digest})).hexdigest()
        # What the AI knows, not what callers are promised: a change is used at once, without turning calling on again.
        from abenext_engage.business import for_calls
        route["business"]=for_calls()
    if mode==local.MODE:
        route["consent_language"]=consent_language
        if extended:route["session_resumption"]=True
        if consent_audio:
            route["consent_audio"]=consent_audio
            route["digest"]=hashlib.sha256(canonical({"base_digest":digest,"consent_audio":consent_audio})).hexdigest()
    # Offline preview records are not sent to a provider until the site owner
    # explicitly enables this use. Only this site's reviewed entries qualify.
    knowledge_hash=None
    if flag("abenext_engage_live_knowledge_enabled"):
        from abenext_engage.e4_policy import live_context,KNOWLEDGE_FIELDS
        filters={"status":["in",["Ready","Ready for Preview"]]}
        if doc.language!="English + Urdu":
            filters["language"]=["in",[doc.language,"English + Urdu"]]
        rows=frappe.get_all("ABX Engage Knowledge",filters=filters,
                            fields=list(KNOWLEDGE_FIELDS),order_by="name asc",
                            limit_page_length=501)
        if len(rows)>500:
            raise ValueError("Live knowledge exceeds broker context capacity")
        reference=live_context(rows,doc.language)
        knowledge_hash=hashlib.sha256(reference.encode("utf-8")).hexdigest()
        route["knowledge_context"]=reference
        route["knowledge_digest"]=knowledge_hash
        route["digest"]=hashlib.sha256(canonical({"base_digest":route["digest"],"knowledge_digest":knowledge_hash})).hexdigest()
    if flag("abenext_engage_live_public_search"):
        if mode!="central" or not flag("abenext_engage_live_public_search_confirmed"):
            raise PermissionError("Separate central public-search approval required")
        if flag("abenext_engage_live_knowledge_enabled") or flag("abenext_engage_live_commitment_drafts") or flag("abenext_engage_live_callbacks_enabled"):
            raise PermissionError("Public search cannot be combined with private knowledge or callback workflows")
        # Agent form requires greeting/instructions, but neither is sent in public mode.
        route["greeting"]=""
        route["instructions"]=""
        route["public_search"]=True
        route["digest"]=hashlib.sha256(canonical({"base_digest":route["digest"],"public_search":True})).hexdigest()
    if flag("abenext_engage_live_callbacks_enabled"):
        route["callback_dispatch_allowed"]=True
        if mode=="central":
            route["digest"]=hashlib.sha256(canonical({"base_digest":route["digest"],"commercial_callback":True})).hexdigest()
    if flag("abenext_engage_live_commitment_drafts"):
        if mode==local.MODE or not (settings["transcript"] and settings["automatic_summary"]):
            raise PermissionError("Commitment drafts require separately authorized transcript and summary consent")
        route["commitment_drafts"]=True
        route["digest"]=hashlib.sha256(canonical({"base_digest":route["digest"],"commitment_drafts":True})).hexdigest()
    from abenext_engage.live_media_service import live_setup
    live_setup(route)
    from abenext_engage.live_call_flow import prompt
    prompt(route)
    if opening is not None:prompt(route,direction="outgoing")
    if settings["recording"] or settings["transcript"]:prompt(route,True)
    approval={"site":site,"digest":digest,"public_origin":route["public_origin"],
              "consent_tts_voice":voice,"summary_model":model}
    if company:approval["company_name"]=company
    if opening is not None:approval["opening"]=opening_digest
    if mode==local.MODE:
        approval.update(authority=mode,consent_language=consent_language)
        if extended:approval["session_resumption"]=True
        if consent_audio:
            approval.update(consent_audio=consent_audio)
    if mode=="central" and route.get("callback_dispatch_allowed"):approval["commercial_callback"]=True
    if route.get("public_search"):approval["public_search"]=True
    if knowledge_hash is not None:approval["knowledge_digest"]=knowledge_hash
    if route.get("commitment_drafts"):approval["commitment_drafts"]=True
    acceptance=hashlib.sha256(canonical(approval)).hexdigest()
    if binding(agent)!=(site,digest,settings) or load()!=saved:raise PermissionError("Saved route changed")
    return site,route,acceptance

def readiness():
    """CLI-only safe metadata; never return secrets."""
    require_admin()
    try:
        site,r,acceptance=snapshot()
        mode=local.authority(frappe.conf.get("abenext_engage_live_authority"))
        local_scope=False
        if mode==local.MODE:
            try:
                local.scope(site,r["settings"])
                local_scope=True
            except (ValueError,PermissionError):pass
        return {"authorization_mode":mode,"local_scope_ready":local_scope,"consent_language":r.get("consent_language",r["language"]),"consent_audio":r.get("consent_audio"),"site":site,"agent":r["agent"],"route_digest":r["digest"],"owner_acceptance_digest":acceptance,
                "commitment_drafts_enabled":r.get("commitment_drafts") is True,"knowledge_enabled":flag("abenext_engage_live_knowledge_enabled"),"knowledge_digest":r.get("knowledge_digest"),
                "runtime_flag":flag("abenext_engage_live_runtime_enabled"),
                "owner_acceptance":frappe.conf.get("abenext_engage_live_owner_acceptance")==acceptance,
                "central_grant_check":flag("abenext_engage_grant_check_enabled"),"stop_requested":stopped(private_dir()),
                "live_enabled":False,"reason":"Metadata only; not an authorization or verified provider call."}
    except Exception:return {"ready":False,"live_enabled":False,"reason":"Save the live agent, configuration and approved consent voice first."}

def authorized():
    import time
    from abenext_engage.engage_license_api import require_writable, _v2_load
    require_admin()
    require_writable()
    if local.authority(frappe.conf.get("abenext_engage_live_authority"))!="central":
        raise PermissionError("Central licensing v2 required; local licence authority retired")
    if not flag("abenext_engage_live_runtime_enabled") or stopped(private_dir()):
        raise PermissionError("Explicit owner enablement required")
    load_key(private_dir())
    site,route,acceptance=snapshot()
    if frappe.conf.get("abenext_engage_live_owner_acceptance")!=acceptance:
        raise PermissionError("Exact route approval required")
    data=_v2_load()
    features=set(data["entitlement"]["payload"]["features"])
    for direction in ("incoming","outgoing"):
        if route["settings"][direction] and "engage.calls_"+direction not in features:
            raise PermissionError("Call direction not entitled")
    if route["settings"]["automatic_summary"] and "engage.call_review" not in features:
        raise PermissionError("Automatic review not entitled")
    expiry=min(time.time()+120,data["entitlement"]["payload"]["offline_valid_until"])
    if expiry<=time.time() or snapshot()!=(site,route,acceptance) or stopped(private_dir()):
        raise PermissionError("Route or entitlement changed")
    return {"route":{**route,"authorized":True,"authorization_mode":"central",
                     "central_callback_entitled":route.get("callback_dispatch_allowed") is True and "engage.calls_outgoing" in features},"expires":expiry}
