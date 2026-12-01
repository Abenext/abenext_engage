"""Explicit site-operator-approved local gateway, no DNS or remote URL routing."""
import re
from urllib.parse import urlsplit

PROVIDERS=("Ollama","Custom AI Provider")

def validate_gateway(provider,profile,approved):
    if provider not in PROVIDERS or not isinstance(approved,dict):
        raise ValueError("Gateway not approved")
    endpoint=profile["endpoint"]
    u=urlsplit(endpoint)
    # Exact literal IPv4 loopback origin, explicit nonprivileged port, no paths/credentials.
    if (not isinstance(endpoint,str) or not re.fullmatch(r"http://127\.0\.0\.1:[0-9]{4,5}",endpoint)
            or u.port is None or not 1024<=u.port<=65535 or approved.get(provider)!=endpoint):
        raise ValueError("Exact operator-approved local origin required")
    key=profile["key"]
    if key and not re.fullmatch(r"[!-~]{8,1024}",key):
        raise ValueError("Invalid gateway key")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./:-]{0,119}",profile["model"]):
        raise ValueError("Invalid model identifier")
    return {"gateway_provider":provider,"gateway_origin":endpoint,"gateway_key":key,"gateway_model":profile["model"]}

def chat_request(gateway,system,text):
    provider=gateway["gateway_provider"]
    auth={"Authorization":"Bearer "+gateway["gateway_key"]} if gateway["gateway_key"] else {}
    messages=[{"role":"system","content":system},{"role":"user","content":text}]
    body={"model":gateway["gateway_model"],"messages":messages,"stream":False}
    if provider=="Ollama":
        return gateway["gateway_origin"]+"/api/chat",auth,{**body,"options":{"num_predict":128}}
    if provider=="Custom AI Provider":
        return gateway["gateway_origin"]+"/v1/chat/completions",auth,{**body,"max_tokens":128}
    raise ValueError("Unknown gateway provider")

def chat_result(provider,reply):
    if provider=="Ollama":
        if reply.get("done") is not True or reply.get("done_reason") not in ("stop","length"):
            raise ValueError("Incomplete reply")
        message=reply["message"]
    elif provider=="Custom AI Provider":
        choices=reply.get("choices")
        if not isinstance(choices,list) or len(choices)!=1 or choices[0].get("finish_reason") not in ("stop","length"):
            raise ValueError("Incomplete reply")
        message=choices[0]["message"]
    else:
        raise ValueError("Unknown gateway provider")
    if message.get("role")!="assistant" or message.get("tool_calls") or message.get("function_call") or not isinstance(message.get("content"),str):
        raise ValueError("Unexpected gateway content")
    text=message["content"].strip()
    if not text or len(text)>1000:
        raise ValueError("Speech response limit")
    return text
