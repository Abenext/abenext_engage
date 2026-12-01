"""Validate offline connection metadata. Never connect or accept credentials."""
import re
from urllib.parse import urlsplit
from abenext_engage.agent_policy import validate_voice_selection, selection_label

METHODS = ("SIP Trunk", "Voice API", "Existing PBX", "Other")
TRANSPORTS = ("", "TLS", "TCP", "UDP")


def hostname(value):
    if not isinstance(value, str) or len(value) > 253:
        raise ValueError("Invalid host")
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", value):
        raise ValueError("Enter a hostname only, without credentials or URL")
    if any(not label or len(label) > 63 or label.startswith("-") or label.endswith("-") for label in value.split(".")):
        raise ValueError("Invalid host")
    return value.lower()


def validate_provider(connection_name, voice_country, voice_provider, connection_type,
                      custom_country=None, custom_provider=None, sip_host=None, sip_port=None,
                      sip_transport=None, api_base_url=None):
    data = validate_voice_selection(voice_country, custom_country, voice_provider, custom_provider)
    if not data["voice_country"] or not data["voice_provider"]:
        raise ValueError("Country and provider are required")
    if connection_type not in METHODS:
        raise ValueError("Select a connection type")
    data.update(connection_name=selection_label(connection_name, "connection name"),
                connection_type=connection_type, sip_host="", sip_port=0, sip_transport="",
                api_base_url="", status="Draft")
    if connection_type in ("SIP Trunk", "Existing PBX"):
        if sip_host:
            data["sip_host"] = hostname(sip_host)
        if sip_port not in (None, "", 0, "0"):
            if isinstance(sip_port, bool) or not re.fullmatch(r"[0-9]{1,5}", str(sip_port)) or not 1 <= int(sip_port) <= 65535:
                raise ValueError("Port must be 1 to 65535")
            data["sip_port"] = int(sip_port)
        transport = sip_transport or ""
        if transport not in TRANSPORTS:
            raise ValueError("Invalid transport")
        data["sip_transport"] = transport
    elif connection_type == "Voice API" and api_base_url:
        if not isinstance(api_base_url, str) or len(api_base_url) > 140 or any(ch.isspace() for ch in api_base_url):
            raise ValueError("Invalid HTTPS base URL")
        try:
            parsed = urlsplit(api_base_url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or "@" in parsed.netloc:
                raise ValueError("Enter HTTPS base URL without credentials, query or fragment")
            hostname(parsed.hostname)
            if parsed.port is not None and not 1 <= parsed.port <= 65535:
                raise ValueError("Invalid port")
            if not re.fullmatch(r"/?[A-Za-z0-9/._~-]*", parsed.path):
                raise ValueError("Invalid API path")
        except (ValueError, TypeError):
            raise ValueError("Enter a valid HTTPS base URL without credentials")
        data["api_base_url"] = api_base_url
    return data
