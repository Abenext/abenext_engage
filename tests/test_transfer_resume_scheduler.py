import hashlib
import io
import os
import tempfile
import unittest
import wave
from pathlib import Path
from xml.etree.ElementTree import fromstring
from unittest.mock import patch
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_phone_policy import defaults
from abenext_engage.transfer_history import append_observation
from abenext_engage.transfer_resume import issue_resume
from abenext_engage.transfer_consent_assets import load_private_wav
from abenext_engage.transfer_callback_scheduler import CallbackScheduler

class ResumeTests(unittest.TestCase):
    def test_rotate_once_and_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            initialize(tmp);ledger=Ledger(tmp)
            req="out:"+"a"*32;sid="CA"+"b"*32;digest="c"*64
            cfg={**defaults(),"outgoing":True};base="https://example.invalid"
            ledger.reserve(req,digest,"outgoing","+12025550101",cfg)
            ledger.bind(req,sid);ledger.archive_route({"authorized":True,"digest":digest,
                "account_sid":"AC"+"d"*32,"auth_token":"fixture","calling_number":"+12025550102",
                "settings":cfg,"public_origin":base})
            ledger.advance_consent(req,sid,digest,1)
            old=ledger.issue_media(req,sid,digest);ledger.claim_media(old,sid,digest)
            for seq,event,size in [(1,"announcement_completed",0),(2,"ringing",1),(3,"busy",0)]:
                append_observation(ledger,req,sid,digest,"no_answer",event,seq,size)
            evidence=dict(old_relay_closed=True,old_socket_released=True,hold_stopped=True,
                bridge_released=True,parent_present=True,fresh_authorization=True,stopped=False,remaining_seconds=15)
            with self.assertRaises(Denied):
                issue_resume(ledger,req,sid,digest,cfg,base,evidence={**evidence,"old_socket_released":False})
            xml=issue_resume(ledger,req,sid,digest,cfg,base,evidence=evidence)
            token=fromstring(xml).find("Connect/Stream/Parameter").get("value")
            with self.assertRaises(Denied):ledger.claim_media(old,sid,digest)
            self.assertEqual(ledger.claim_media(token,sid,digest),req)
            with self.assertRaises(Denied):issue_resume(ledger,req,sid,digest,cfg,base,evidence=evidence)
    def test_private_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"engage-transfer-audio";root.mkdir(mode=0o700)
            out=io.BytesIO()
            with wave.open(out,"wb") as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(bytes(320))
            raw=out.getvalue();sha=hashlib.sha256(raw).hexdigest()
            path=root/"hold.wav";path.write_bytes(raw);path.chmod(0o600)
            self.assertEqual(load_private_wav(tmp,"hold.wav",sha),raw)
            with self.assertRaises(ValueError):load_private_wav(tmp,"../hold.wav",sha)
            (root/"link.wav").symlink_to(path)
            with self.assertRaises(OSError):load_private_wav(tmp,"link.wav",sha)
            with self.assertRaises(ValueError):load_private_wav(tmp,"hold.wav","0"*64)

class SchedulerTests(unittest.IsolatedAsyncioTestCase):
    async def test_stop_and_single_due(self):
        class LedgerStub:
            def active_calls(self):return []
        calls=[];stopped=False
        async def resolve(request):return {}
        async def dispatch(ledger,request,resolver,flow,carrier):
            await resolver(request);calls.append(request);return {"submitted":True}
        scheduler=CallbackScheduler(LedgerStub(),resolve,None,None,lambda:stopped)
        with patch("abenext_engage.transfer_callback_scheduler.due_callback_reviews",return_value=[{"request":"first"},{"request":"second"}]),patch("abenext_engage.transfer_callback_scheduler.dispatch_due",side_effect=dispatch):
            self.assertTrue(await scheduler.tick())
            stopped=True
            self.assertFalse(await scheduler.tick())
        self.assertEqual(calls,["first"])
