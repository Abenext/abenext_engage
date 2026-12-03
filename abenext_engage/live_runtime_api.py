"""Read-only local deployment check. Never accepts arbitrary URLs or calls providers."""
import json
import urllib.request
import frappe
from abenext_engage import __version__
from abenext_engage.agent_api import require_admin
from abenext_engage.live_runtime_policy import DEFAULT_PORT,HEALTH_PATH,locked_health,production_health,port

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def local_health():
    result={"service_reachable":False,"version_match":False,"mode":"unconfirmed","live_enabled":False,"provider_requests":0,"reason":"Local health unavailable"}
    try:
        configured=frappe.conf.get("abenext_engage_live_media_port")
        if isinstance(configured,str) and configured.isascii() and configured.isdecimal():configured=int(configured)
        listen=port(DEFAULT_PORT if configured is None else configured)
        result["port"]=listen
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        with opener.open("http://127.0.0.1:"+str(listen)+HEALTH_PATH,timeout=3) as res:
            raw=res.read(2049)
            if res.status!=200 or len(raw)>2048:
                raise ValueError("Health response limit")
        actual=json.loads(raw)
        if not isinstance(actual,dict) or not isinstance(actual.get("version"),str):raise ValueError("Health identity invalid")
        mode=actual.get("mode")
        if mode=="locked":
            expected=locked_health(str(frappe.local.site),actual["version"])
            valid=actual==expected and actual.get("live_enabled") is False and type(actual.get("provider_requests")) is int
        elif mode=="production":
            expected=production_health(str(frappe.local.site),actual["version"],actual.get("live_enabled"))
            valid=actual==expected
        else:valid=False
        if not valid:
            result["reason"]="Local service identity mismatch"
            return result
        same=actual["version"]==__version__
        result.update(service_reachable=True,version_match=same,mode=mode,service_version=actual["version"],
                      live_enabled=mode=="production" and same and actual["live_enabled"] is True,
                      provider_requests=0 if mode=="locked" else None,
                      reason=("Production media service reachable" if mode=="production" else "Locked media service reachable") if same else "Media service restart required: version mismatch")
    except Exception as exc:
        result["reason"]="Local health check failed ("+type(exc).__name__+")"
    return result

@frappe.whitelist(methods=["GET"])
def status():
    require_admin()
    return local_health()
