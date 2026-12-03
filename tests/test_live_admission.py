import asyncio
import copy
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from abenext_engage.live_admission import Admission,guarded_relay
from abenext_engage.live_authorization_policy import approval_digest,canonical
from abenext_engage.live_phone_policy import defaults

class AdmissionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.private=Path(tmp.name)
        self.key=Ed25519PrivateKey.generate()
        self.site="example.invalid"
        options=defaults();options.update(incoming=True)
        self.digest=approval_digest(self.site,"a"*64,"b"*32,options)
        self.snapshot={"provider_fingerprint":"a"*64,"revision":"b"*32,"route":{"digest":self.digest,"settings":options}}
        self.approved=True
        self.calls=0
        self.mutate=False
        self.admission=Admission(self.site,self.private,self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),self.load,self.grant,self.acceptance)
    async def load(self):return copy.deepcopy(self.snapshot)
    async def acceptance(self,digest):return self.approved and digest==self.digest
    async def grant(self,site,digest):
        self.calls+=1
        now=dt.datetime.now(dt.timezone.utc)
        g={"product":"abenext_engage","site":site,"route_digest":digest,"not_before":now.isoformat(),"expires":(now+dt.timedelta(minutes=5)).isoformat(),"directions":["incoming"],"max_daily_calls":3,"max_seconds":60,"artifacts":False}
        if self.mutate:self.snapshot["revision"]="c"*32
        return g,self.key.sign(canonical(g))
    async def test_fresh_grant_every_admission(self):
        self.assertTrue((await self.admission.current())["authorized"])
        self.assertTrue((await self.admission.current())["authorized"])
        self.assertEqual(self.calls,2)
    async def test_stop_and_owner_approval(self):
        self.approved=False
        with self.assertRaises(PermissionError):await self.admission.current()
        self.approved=True
        (self.private/"engage-live-stop").touch()
        with self.assertRaises(PermissionError):await self.admission.current()
        self.assertEqual(self.calls,0)
    async def test_changed_snapshot_denied(self):
        self.mutate=True
        with self.assertRaises(PermissionError):await self.admission.current()
    async def test_active_audio_cancellation(self):
        entered=asyncio.Event();closed=asyncio.Event();stop=asyncio.Event()
        async def relay():
            entered.set()
            try:await asyncio.Future()
            finally:closed.set()
        task=asyncio.create_task(guarded_relay(relay,stop.is_set,interval=.01))
        await asyncio.wait_for(entered.wait(),1)
        stop.set()
        with self.assertRaises(PermissionError):await asyncio.wait_for(task,1)
        self.assertTrue(closed.is_set())
