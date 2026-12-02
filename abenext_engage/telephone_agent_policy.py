"""Build an isolated proof payload from saved credentials and operator authorization.
No Frappe, storage or network. The caller must enforce site and administrator gates.
"""
from abenext_engage.e1_policy import validate_config
from abenext_engage.agent_policy import valid_id

def build(policy, agent, connection, settings, carrier, key, now=None):
    if not isinstance(policy,dict) or policy.get("agent")!=agent.get("name") or not valid_id(agent.get("name")):
        raise ValueError("Exact authorized agent required")
    if (policy.get("connection")!=connection.get("name") or agent.get("provider_connection")!=connection.get("name")
            or not valid_id(connection.get("name")) or agent.get("status")!="Draft"
            or connection.get("status")!="Draft" or connection.get("voice_provider")!="Twilio"
            or connection.get("connection_type")!="Voice API" or settings.get("ai_provider")!="Google Gemini"):
        raise ValueError("Authorized saved Twilio and Gemini route required")
    if policy.get("from_number")!=carrier.get("calling_number") or policy.get("account_sid")!=carrier.get("sid"):
        raise ValueError("Saved carrier identity changed; new authorization required")
    if policy.get("model")!=settings.get("ai_model") or policy.get("voice")!=settings.get("ai_voice") or policy.get("language")!=agent.get("language"):
        raise ValueError("Saved AI selection changed; new authorization required")
    allowed=("mode","authorized","consent_confirmed","provider_budget_confirmed","expires_utc","from_number","to_number",
             "public_base","max_seconds","port","gemini_telephone_authorized","inbound_authorized","artifact_retention_days",
             "gemini_artifacts_authorized","recording_enabled","recording_consent_confirmed","transcript_enabled","transcript_consent_confirmed","automatic_greeting")
    result={k:policy[k] for k in allowed if k in policy}
    result.update(ai_provider="Google Gemini",account_sid=carrier["sid"],auth_token=carrier["token"],gemini_api_key=key,
                  model=settings["ai_model"],voice=settings["ai_voice"],language=agent["language"],recording_enabled=policy.get("recording_enabled",False))
    if policy.get("agent_context_authorized") is True:
        result.update(greeting=agent.get("greeting",""),instructions=agent.get("instructions",""))
    elif result.get("automatic_greeting"):
        raise ValueError("Saved agent greeting requires separate context authorization")
    return validate_config(result,now)
