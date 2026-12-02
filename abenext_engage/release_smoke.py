"""Administrator CLI local smoke. No customer records, provider I/O or database writes."""
import frappe
from abenext_engage.e2_api import require_admin
from abenext_engage.release_check import verify
from abenext_engage.testing_matrix import milestones
from abenext_engage.install_setup import status
from abenext_engage.common_voice_api import runtime
from abenext_engage.rtp_media import self_test
from abenext_engage.rtp_loopback import transport_test
from abenext_engage.sip_local import signaling_test
from abenext_engage.http_smoke import run as http_test
from abenext_engage import __version__

def run(confirmation=None):
    require_admin()
    if getattr(frappe.local,"request",None) or confirmation!="RUN_LOCAL_ENGAGE_SMOKE":
        raise RuntimeError("Explicit Administrator CLI local smoke authorization required")
    checks={}
    for name,func in (("structural",verify),("encryption",status),("runtime_present",lambda:runtime().is_file()),("rtp",self_test),("udp",transport_test),("sip",signaling_test),("http",http_test)):
        try:
            result=func()
            passed=bool(result) if name=="runtime_present" else result.get("encryption_key_format_valid") is True if name=="encryption" else True
            checks[name]={"passed":passed,"evidence":result}
        except Exception:
            checks[name]={"passed":False,"reason":"Local check failed; review installed source, schema or host socket permissions."}
    return {"version":__version__,"local_checks_passed":all(x["passed"] for x in checks.values()),"checks":checks,"milestones":milestones(),"production_accepted":False,"external_requests":0,"database_writes":False}
