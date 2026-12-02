"""Optional isolated SIP TLS connectivity probe, not SIP registration.

Connect only to an operator-pinned public IP, with certificate hostname
verification and a bounded timeout. No DNS, credentials, SIP packets or call.
"""
import ipaddress
import re
import socket
import ssl
from abenext_engage.agent_policy import valid_id
from abenext_engage.provider_policy import hostname

def approved_target(name,connection,approved):
    if not valid_id(name) or not isinstance(approved,dict):
        raise ValueError("Explicit saved connection approval required")
    item=approved.get(name)
    if not isinstance(item,dict) or set(item)!={"host","port","ip"}:
        raise ValueError("Exact approved TLS endpoint required")
    if connection.get("method") not in ("SIP Trunk","Existing PBX") or connection.get("transport")!="TLS":
        raise ValueError("TLS SIP draft required")
    host=hostname(item["host"])
    if host!=connection.get("host") or "." not in host or not re.search(r"[a-z]",host.rsplit(".",1)[1]):
        raise ValueError("Approved certificate hostname mismatch")
    port=item["port"]
    if type(port) is not int or not 1024<=port<=65535 or port!=connection.get("port"):
        raise ValueError("Approved SIP port mismatch")
    ip=ipaddress.ip_address(item["ip"])
    if ip.version!=4 or not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback or ip.is_link_local:
        raise ValueError("Approved public IPv4 address required")
    return (host,port,str(ip))

def probe(target,connector=None,context=None):
    if not isinstance(target,tuple) or len(target)!=3:
        raise ValueError("Approved target required")
    host,port,ip=target
    # Revalidate even if called directly, never resolve supplied hostname.
    target=approved_target("abcdefghij",{"method":"SIP Trunk","transport":"TLS","host":host,"port":port},{"abcdefghij":{"host":host,"port":port,"ip":ip}})
    connector=connector or socket.create_connection
    context=context or ssl.create_default_context()
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    if context.verify_mode!=ssl.CERT_REQUIRED or not context.check_hostname:
        raise ValueError("Certificate and hostname validation required")
    try:
        with connector((target[2],target[1]),timeout=5) as raw:
            raw.settimeout(5)
            with context.wrap_socket(raw,server_hostname=target[0]) as secure:
                if secure.version() not in ("TLSv1.2","TLSv1.3") or not secure.getpeercert():
                    raise ValueError("TLS peer certificate not verified")
        return {"verified":True,"reason":"TLS transport and hostname certificate verified; SIP registration, account authentication and calling not tested.","registration_verified":False,"live_calls_enabled":False}
    except (OSError,ValueError):
        return {"verified":False,"reason":"TLS connection or hostname certificate could not be verified.","registration_verified":False,"live_calls_enabled":False}
