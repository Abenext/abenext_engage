"""Site-authorized text adapter selection; no arbitrary network origin."""
import hashlib
import re
from abenext_engage.ai_policy import MODELS,validate_key
from abenext_engage.agent_policy import valid_id
from abenext_engage.local_gateway_policy import validate_gateway

def profile_payload(provider,profile,approved):
    model=profile["model"]
    if provider=="OpenAI":
        if model not in MODELS or profile["endpoint"]:
            raise ValueError("OpenAI Realtime model required")
        return {"provider":provider,"model":model,"key":validate_key(profile["key"])}
    if provider=="Anthropic Claude":
        if not re.fullmatch(r"claude-[A-Za-z0-9_.-]{1,113}",model) or profile["endpoint"] or not re.fullmatch(r"[!-~]{8,1024}",profile["key"]):
            raise ValueError("Claude profile invalid")
        return {"provider":provider,"model":model,"key":profile["key"]}
    if provider in ("Ollama","Custom AI Provider"):
        return {"provider":provider,"model":model,**validate_gateway(provider,profile,approved)}
    raise ValueError("Text adapter unavailable")

def bound_session(label,agent,provider,model,revision):
    if not isinstance(label,str) or not re.fullmatch(r"TEST-AI-[a-f0-9]{32}",label) or not valid_id(agent):
        raise ValueError("Invalid session or agent")
    return "TEST-AI-"+hashlib.sha256("\n".join((label,agent,provider,model,revision)).encode()).hexdigest()[:32]
