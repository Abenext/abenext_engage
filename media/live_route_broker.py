"""Private subprocess bridge. Credentials are returned only on an internal pipe."""
import argparse
import contextlib
import json
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sites",required=True,type=Path)
    p.add_argument("--site",required=True)
    p.add_argument("--local-standby",action="store_true")
    p.add_argument("--claim-call",action="store_true")
    p.add_argument("--summarize",action="store_true")
    p.add_argument("--follow-ups",action="store_true")
    a=p.parse_args()
    if sys.stdout.isatty():raise RuntimeError("Internal pipe required")
    from abenext_engage.live_runtime_policy import site_name
    site_name(a.site)
    sites=a.sites.resolve(strict=True)
    if not (sites/a.site/"site_config.json").is_file():raise ValueError("Exact site required")
    import frappe
    with contextlib.redirect_stdout(sys.stderr):
        os.chdir(sites)
        frappe.init(site=a.site,sites_path=str(sites))
        try:
            frappe.connect()
            frappe.set_user("Administrator")
            if a.local_standby:
                from abenext_engage.live_renewal import enabled
                if not enabled():raise PermissionError("Explicit local standby opt-in required")
            from abenext_engage.live_route_source import authorized
            if a.claim_call:
                raw=sys.stdin.buffer.read(16385)
                if len(raw)>16384:raise ValueError("Internal request too large")
                data=json.loads(raw)
                if set(data)!={"request","direction","route_digest","number","purpose"}:raise ValueError("Exact claim required")
                from abenext_engage.engage_license_api import claim_live_call
                result=claim_live_call(**data)
            elif a.follow_ups:
                from abenext_engage.execution_scheduler import tick
                tick()
                frappe.db.commit()
                result={"done":True}
            elif a.summarize:
                raw=sys.stdin.buffer.read(4097)
                if len(raw)>4096:raise ValueError("Internal request too large")
                data=json.loads(raw)
                if set(data)!={"request","route_digest"}:raise ValueError("Exact summary identity required")
                from abenext_engage.engage_license_api import licensed_live_summary
                result=licensed_live_summary(**data)
            else:result=authorized()
        finally:frappe.destroy()
    sys.stdout.write(json.dumps(result,separators=(",",":"),ensure_ascii=True))
if __name__=="__main__":
    try:main()
    except BaseException:sys.exit(1)
