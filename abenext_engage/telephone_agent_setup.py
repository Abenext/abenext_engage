"""Administrator-only isolated operator bridge; no guest routes or credential export."""
import frappe
from abenext_engage.common_voice_api import selected
from abenext_engage.provider_credentials import check_provider, DT
from abenext_engage.telephone_agent_policy import build

def payload(agent):
    from abenext_engage.proof import test_gate
    from abenext_engage import twilio_setup_api, gemini_setup
    test_gate()
    policy=frappe.conf.get("abenext_engage_isolated_telephone_policy")
    if not isinstance(policy,dict) or policy.get("agent")!=agent:
        raise ValueError("Site operator must authorize this exact saved agent")
    doc,settings=selected(agent)
    name=doc.get("provider_connection")
    check_provider(name)
    connection=frappe.db.get_value(DT,name,["name","status","voice_provider","connection_type"],as_dict=True)
    twilio_setup_api.gate()
    gemini_setup.gate()
    return build(policy,doc.as_dict(),connection,settings,twilio_setup_api.load(name),gemini_setup.load())
