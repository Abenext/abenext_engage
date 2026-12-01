"""Credential storage policy for provider-neutral draft connections, no network calls."""
import re
from abenext_engage.provider_catalog import PROVIDERS
from abenext_engage.provider_policy import METHODS

def identity(row):
    provider=row["voice_provider"]
    method=row["connection_type"]
    if provider not in PROVIDERS or not provider or method not in METHODS:
        raise ValueError("Unknown provider or method")
    if provider=="Twilio" and method=="Voice API":
        raise ValueError("Use existing Twilio account setup")
    return {"provider":provider,"method":method,"custom":row.get("custom_provider") or "",
            "host":row.get("sip_host") or "","port":int(row.get("sip_port") or 0),
            "transport":row.get("sip_transport") or "","endpoint":row.get("api_base_url") or ""}

def validate(values):
    limits={"auth":16,"account":160,"secret":1200,"extra":900,"number":16}
    if not isinstance(values,dict) or set(values)!=set(limits):
        raise ValueError("Invalid credential fields")
    for field,limit in limits.items():
        value=values[field]
        if not isinstance(value,str) or len(value)>limit or any(ord(c)<32 and not (field=="extra" and c in "\r\n\t") or ord(c)==127 for c in value):
            raise ValueError("Invalid credential field")
    if values["auth"] not in ("credential","ip"):
        raise ValueError("Select authentication method")
    if values["auth"]=="credential" and not (values["secret"].strip() or values["extra"].strip()):
        raise ValueError("Credential required")
    if values["auth"]=="ip" and (values["secret"] or values["extra"]):
        raise ValueError("IP authentication must not include secrets")
    if values["number"] and not re.fullmatch(r"\+[1-9][0-9]{7,14}",values["number"]):
        raise ValueError("Use E.164 number")
    return dict(values)
