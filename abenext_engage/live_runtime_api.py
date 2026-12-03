"""Read-only local deployment check. Never accepts arbitrary URLs or calls providers."""
import json
import urllib.request
import frappe
from abenext_engage import __version__
from abenext_engage.agent_api import require_admin
from abenext_engage.live_runtime_policy import DEFAULT_PORT,HEALTH_PATH,locked_health,port

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def local_health():
    try:
        listen=port(frappe.conf.get("abenext_engage_live_media_port",DEFAULT_PORT))
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        with opener.open("http://127.0.0.1:"+str(listen)+HEALTH_PATH,timeout=3) as res:
            raw=res.read(2049)
            if res.status!=200 or len(raw)>2048:
                raise ValueError("Health response limit")
        expected=locked_health(frappe.local.site,__version__)
        actual=json.loads(raw)
        ready=actual==expected
    except Exception:
        ready=False
    return {"service_reachable":ready,"mode":"locked" if ready else "unconfirmed",
            "live_enabled":False,"provider_requests":0}

@frappe.whitelist(methods=["GET"])
def status():
    require_admin()
    return local_health()
