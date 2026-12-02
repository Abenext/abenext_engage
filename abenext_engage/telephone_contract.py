"""Provider-neutral offline telephone route and normalized lifecycle contract.
No network, guest endpoint, persistent state or authority to dial.
"""
from abenext_engage.provider_catalog import PROVIDERS
from abenext_engage.provider_policy import METHODS
from abenext_engage.agent_policy import valid_id
from abenext_engage.voice_connection_verify import PROVIDERS as READ_PROVIDERS

AI_PREVIEW=("Google Gemini","OpenAI","Azure OpenAI","Deepgram","Anthropic Claude","ElevenLabs","Ollama","Custom AI Provider")
STATES=("reserved","ringing","answered","completed","busy","failed","no-answer","canceled","uncertain")
TERMINAL=frozenset(STATES[3:])
TRANSITIONS={"reserved":frozenset(STATES[1:]),"ringing":frozenset(STATES[2:]),"answered":frozenset(("completed","failed","canceled","uncertain"))}

def route(connection,agent,direction):
    if direction not in ("inbound","outbound") or not valid_id(connection.get("name")) or agent.get("provider_connection")!=connection["name"]:
        raise ValueError("Saved matching connection and direction required")
    provider=connection.get("voice_provider")
    method=connection.get("connection_type")
    ai=agent.get("ai_provider")
    if provider not in PROVIDERS or not provider or method not in METHODS or ai not in AI_PREVIEW:
        raise ValueError("Unsupported provider selection")
    if connection.get("status")!="Draft" or agent.get("status")!="Draft":
        raise ValueError("Draft selection required")
    family="sip-pbx" if method in ("SIP Trunk","Existing PBX") else "voice-api" if method=="Voice API" else "custom"
    proof=provider=="Twilio" and method=="Voice API" and ai in ("OpenAI","Google Gemini")
    return {"connection":connection["name"],"provider":provider,"family":family,"ai_provider":ai,"direction":direction,
            "remote_metadata_adapter":method=="Voice API" and (provider=="Twilio" or provider in READ_PROVIDERS),
            "isolated_proof_exists":proof,"live_enabled":False,
            "reason":"Existing isolated proof requires separate authorization" if proof else "Selected media adapter not accepted"}

def advance(state,event):
    """Deduplicate one normalized event; terminal uncertainty must never trigger redial."""
    import re
    if not isinstance(state,dict) or not isinstance(event,dict):
        raise ValueError("Invalid call state")
    status=state.get("status")
    target=event.get("status")
    seen=state.get("event_ids")
    key=event.get("event_id")
    if status not in STATES or target not in STATES or not isinstance(seen,list) or len(seen)>1000 or not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",key):
        raise ValueError("Invalid normalized event")
    if state.get("call_id")!=event.get("call_id") or not state.get("call_id"):
        raise ValueError("Call identity mismatch")
    if key in seen or status in TERMINAL or target==status:
        return dict(state)
    if target not in TRANSITIONS[status] or len(seen)>=1000:
        raise ValueError("Invalid lifecycle transition")
    return {**state,"status":target,"event_ids":[*seen,key]}
