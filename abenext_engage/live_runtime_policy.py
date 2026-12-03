"""Local deployment configuration, deliberately not a live entitlement."""
import re

DEFAULT_PORT=18765
HEALTH_PATH="/engage-live/health"

def port(value):
    if type(value) is not int or not 1024<=value<=65535:
        raise ValueError("Explicit unprivileged loopback port required")
    return value

def site_name(value):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}",value) or ".." in value or value.endswith("."):
        raise ValueError("Invalid site name")
    return value

def locked_health(site,version):
    return {"service":"abenext-engage-media","site":site_name(site),"version":version,
            "mode":"locked","live_enabled":False,"provider_requests":0}

def production_health(site,version,enabled):
    if type(enabled) is not bool:raise ValueError("Boolean health state required")
    return {"service":"abenext-engage-media","site":site_name(site),"version":version,
            "mode":"production","live_enabled":enabled}
