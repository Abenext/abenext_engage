"""Injectable proposed admission guard; no production entrypoint or implicit grant."""
import asyncio
import datetime as dt
import hmac
import os
from pathlib import Path
from abenext_engage.live_authorization_policy import verify_grant,check_settings,approval_digest
from abenext_engage.live_phone_policy import validate
from abenext_engage.live_runtime_policy import site_name

def stopped(private):
    # Any object (including a broken symlink) at the stop path denies admission.
    return os.path.lexists(Path(private)/"engage-live-stop")

class Admission:
    """Trusted internal loaders only. Every admission obtains a fresh signed grant.

    load_snapshot must provide an independently verified provider fingerprint
    binding all route attributes and credential revisions, not a request body.
    load_grant returns (grant, signature bytes) from an authenticated authority.
    acceptance is an injected owner-approval check; no default acceptance.
    This building block is not wired into the locked deployment entrypoint.
    """
    def __init__(self,site,private,public_key,load_snapshot,load_grant,acceptance):
        self.site=site_name(site)
        self.private=Path(private)
        self.public_key=public_key
        self.load_snapshot=load_snapshot
        self.load_grant=load_grant
        self.acceptance=acceptance

    async def current(self):
        if stopped(self.private):
            raise PermissionError("Operator stop requested")
        snapshot=await asyncio.wait_for(self.load_snapshot(),2)
        if not isinstance(snapshot,dict) or set(snapshot)!={"provider_fingerprint","revision","route"}:
            raise PermissionError("Exact internal snapshot required")
        route=dict(snapshot["route"])
        options=validate(route["settings"])
        digest=approval_digest(self.site,snapshot["provider_fingerprint"],snapshot["revision"],options)
        if route.get("digest")!=digest or await self.acceptance(digest) is not True:
            raise PermissionError("Route acceptance absent")
        grant,signature=await asyncio.wait_for(self.load_grant(self.site,digest),3)
        verified=verify_grant(grant,signature,self.public_key,self.site,digest)
        start=dt.datetime.fromisoformat(verified["not_before"])
        end=dt.datetime.fromisoformat(verified["expires"])
        if end-start>dt.timedelta(minutes=5):
            raise PermissionError("Short-lived central grant required")
        check_settings(verified,options)
        latest=await asyncio.wait_for(self.load_snapshot(),2)
        if latest!=snapshot or stopped(self.private):
            raise PermissionError("Route changed or stopped during authorization")
        return {**route,"settings":options,"authorized":True}

async def guarded_relay(run,stop_check,*,interval=.25):
    """Cancel local audio relay on stop. Does not claim carrier hangup."""
    async def monitor():
        while True:
            if stop_check():
                raise PermissionError("Operator stop requested")
            await asyncio.sleep(interval)
    if stop_check():
        raise PermissionError("Operator stop requested")
    work=asyncio.create_task(run())
    guard=asyncio.create_task(monitor())
    try:
        done,_=await asyncio.wait((work,guard),return_when=asyncio.FIRST_COMPLETED)
        if guard in done:
            await guard
        return await work
    finally:
        for task in (work,guard):
            if not task.done():task.cancel()
        await asyncio.gather(work,guard,return_exceptions=True)
