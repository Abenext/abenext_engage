import tempfile
import time
import unittest
import io
import wave
from xml.etree.ElementTree import fromstring
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_artifact_worker import wav
from abenext_engage.live_phone_policy import defaults
from abenext_engage.transfer_resume import issue_resume
from abenext_engage.transfer_history import append_observation

class RecordingSegmentTests(unittest.TestCase):
    def test_park_resume_finalize_preserves_only_ai_segments(self):
        with tempfile.TemporaryDirectory() as private:
            initialize(private);ledger=Ledger(private)
            req="out:"+"a"*32;sid="CA"+"b"*32;digest="c"*64
            cfg={**defaults(),"outgoing":True,"recording":True,"transcript":True}
            base="https://example.invalid"
            ledger.reserve(req,digest,"outgoing","+12025550101",cfg)
            ledger.bind(req,sid)
            ledger.archive_route({"authorized":True,"digest":digest,"settings":cfg,"public_origin":base,
                "account_sid":"AC"+"d"*32,"auth_token":"fixture","calling_number":"+12025550102"})
            ledger.advance_consent(req,sid,digest,1);ledger.advance_consent(req,sid,digest,2)
            old=ledger.issue_media(req,sid,digest,required_stage=2);ledger.claim_media(old,sid,digest)
            for seq,event,size in [(1,"announcement_completed",0),(2,"ringing",1),(3,"busy",0)]:
                append_observation(ledger,req,sid,digest,"human_requested",event,seq,size)
            first=[{"role":"tester","text":"first AI segment"}]
            second=[{"role":"agent","text":"resumed AI segment"}]
            audio=wav(bytes([255])*160)
            ledger.park_media(req,time.time()+300,first,audio,None)
            with self.assertRaises(Denied):ledger.park_media(req,time.time()+300,first,audio,None)
            with self.assertRaises(Denied):ledger.artifact(req,"transcript")
            evidence=dict(old_relay_closed=True,old_socket_released=True,hold_stopped=True,bridge_released=True,
                parent_present=True,fresh_authorization=True,stopped=False,remaining_seconds=15)
            with self.assertRaises(Denied):issue_resume(ledger,req,sid,digest,cfg,base,evidence=evidence)
            xml=issue_resume(ledger,req,sid,digest,cfg,base,evidence={**evidence,"ai_segments_only":True})
            token=fromstring(xml).find("Connect/Stream/Parameter").get("value")
            ledger.claim_media(token,sid,digest)
            ledger.close_media(req,time.time()+600,second,audio,None,False,{})
            import json
            self.assertEqual(json.loads(ledger.artifact(req,"transcript")),first+second)
            with wave.open(io.BytesIO(ledger.artifact(req,"received_audio")),"rb") as r:
                self.assertEqual(r.getnframes(),320)
            self.assertIn('"human_leg_recorded": false',ledger.history()[0]["metrics"])
            with ledger.transaction() as db:
                self.assertIsNone(db.execute("SELECT 1 FROM live_parked_media").fetchone())
