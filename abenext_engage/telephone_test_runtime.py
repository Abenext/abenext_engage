"""Operator-injected, one-attempt test runtime core. No production activation.

No default startup, no HTTP operator control, no implicit provider adapter.
A trusted local launcher must supply the saved immutable route and explicit
short-lived owner authorization; never deserialize a browser's route.
"""
import copy
import hashlib
import math
import os
import stat
import time
from pathlib import Path
from abenext_engage.telephone_test_policy import validate
from abenext_engage.live_phone_policy import defaults
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_media_service import create_app,origin
from abenext_engage.live_call_flow import CallFlow
from abenext_engage.live_admission import stopped
from abenext_engage.telephone_paths import TEST
from abenext_engage.live_authorization_policy import canonical

class SingleAttemptLedger(Ledger):
    """One lifetime reservation in the dedicated test directory, including failures."""
    def reserve(self,request,digest,direction,number,settings,*,now=None):
        # An atomic O_EXCL marker survives crashes before the SQLite reservation.
        # Never remove it on failure or duplicate; reconcile offline before a new test.
        marker=self.private/"attempt.reserved"
        try:
            fd=os.open(marker,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        except FileExistsError:
            raise Denied("Test attempt already reserved; no retry") from None
        with os.fdopen(fd,"wb") as file:
            file.write(b"reserved\n");file.flush();os.fsync(file.fileno())
        d=os.open(self.private,os.O_DIRECTORY|os.O_RDONLY)
        try:os.fsync(d)
        finally:os.close(d)
        return super().reserve(request,digest,direction,number,settings,now=now)

class TestRuntime:
    def __init__(self,private,route,plan,authorization,validator_factory,connect_ai,*,clock=time.time):
        self.private=Path(private)
        if self.private.is_symlink() or not self.private.is_dir():
            raise ValueError("Site-private directory required")
        if not isinstance(authorization,dict) or set(authorization)!={"confirmation","expires","route_fingerprint"} or authorization["confirmation"]!="AUTHORIZE_ONE_FICTIONAL_TELEPHONE_TEST":
            raise PermissionError("Explicit local operator authorization required")
        expiry=authorization["expires"]
        if type(expiry) not in (int,float) or not math.isfinite(expiry) or not clock()+90<=expiry<=clock()+300:
            raise PermissionError("90–300 second test authorization required")
        fingerprint=authorization["route_fingerprint"]
        if not isinstance(fingerprint,str) or len(fingerprint)!=64 or any(c not in "0123456789abcdef" for c in fingerprint):
            raise ValueError("Exact saved route fingerprint required")
        p=validate(plan,route["calling_number"])
        # First carrier acceptance is audio only. Artifact and summary testing
        # requires a separate storage/retention review and later release.
        if any(p[k] for k in ("recording","transcript","summary")):
            raise PermissionError("Initial call acceptance has artifacts disabled")
        origin(route["public_origin"])
        config=defaults()
        config.update(incoming=p["direction"]=="incoming",outgoing=p["direction"]=="outgoing",
                      incoming_mode="approved",outgoing_mode="approved",allowed_numbers=[p["number"]],
                      daily_calls=1,max_seconds=p["seconds"],automatic_greeting=p["greeting"])
        self.admission_open=True
        self.plan=p
        self.expiry=expiry
        self.clock=clock
        self._route=copy.deepcopy(route)
        self._route.update(settings=config,authorized=True,digest=hashlib.sha256(canonical({"route":fingerprint,"plan":p,"expiry":expiry})).hexdigest(),
                           greeting="Hello, this is an authorized Abenext AI test.",
                           instructions="Fictional test only. No real customer data, secrets, transactions or tools.")
        root=self.private/"engage-telephone-test"
        root.mkdir(mode=0o700,exist_ok=True)
        st=root.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:
            raise ValueError("Protected separate test directory required")
        self.ledger=SingleAttemptLedger(root)
        self.flow=CallFlow(self.ledger,self.current,validator_factory,paths=TEST,load_terminal_route=self.terminal_route)
        self.app=create_app(self.ledger,self.current,validator_factory,connect_ai,paths=TEST,
                            stop_check=lambda: not self.admission_open or self.is_stopped(),load_terminal_route=self.terminal_route)
    def is_stopped(self):
        return stopped(self.private) or os.path.lexists(self.ledger.private/"stop") or self.clock()>=self.expiry
    async def current(self):
        if not self.admission_open or self.is_stopped():
            raise PermissionError("Test not admitted, expired or stopped")
        return copy.deepcopy(self._route)
    async def terminal_route(self):
        # Exact original immutable route, only for signed terminal callback.
        return copy.deepcopy(self._route)
    async def outgoing(self,request_id,create_call):
        if self.plan["direction"]!="outgoing":
            raise PermissionError("Incoming-only authorization")
        return await self.flow.outgoing(request_id,self.plan["number"],"AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES",create_call)
    def stop(self):
        path=self.ledger.private/"stop"
        try:fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        except FileExistsError:pass
        else:
            with os.fdopen(fd,"wb") as file:
                file.write(b"stopped\n");file.flush();os.fsync(file.fileno())
        return {"stop_requested":True,"carrier_termination_confirmed":False}
