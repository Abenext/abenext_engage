import tempfile
import time
import unittest
from pathlib import Path
from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_phone_policy import defaults
from abenext_engage.transfer_history import append_observation

class TransferHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        private=Path(self.temp.name)
        initialize(private)
        self.ledger=Ledger(private)
        self.request="out:"+"a"*32
        self.sid="CA"+"b"*32
        self.digest="c"*64
        settings={**defaults(),"outgoing":True}
        self.ledger.reserve(self.request,self.digest,"outgoing","+12025550101",settings)
        self.ledger.bind(self.request,self.sid)
        self.ledger.archive_route({"authorized":True,"digest":self.digest,"account_sid":"AC"+"e"*32,
            "auth_token":"synthetic-fixture","calling_number":"+12025550102",
            "settings":settings,"public_origin":"https://example.invalid"})
        self.ledger.advance_consent(self.request,self.sid,self.digest,1)
        ticket=self.ledger.issue_media(self.request,self.sid,self.digest)
        self.ledger.claim_media(ticket,self.sid,self.digest)

    def add(self,event,sequence,group_size=0):
        return append_observation(self.ledger,self.request,self.sid,self.digest,"no_answer",event,sequence,group_size)

    def test_persist_and_reopen(self):
        self.assertIsNone(self.ledger.history()[0]["transfer_status"])
        self.assertTrue(self.add("announcement_completed",1))
        self.assertTrue(self.add("ringing",2,2))
        self.assertTrue(self.add("busy",3))
        self.assertTrue(self.add("ringing",4,1))
        self.assertTrue(self.add("human_confirmed",5))
        self.assertFalse(self.add("human_confirmed",5))
        reopened=Ledger(self.ledger.private)
        row=reopened.history()[0]
        self.assertEqual(row["transfer_status"],"human_confirmed")
        self.assertEqual(row["transfer_attempt_count"],3)
        self.assertEqual(row["transfer_reason"],"no_answer")
        self.assertNotIn("sid",row)
        with self.assertRaises(Denied):self.add("ringing",6,1)
        with reopened.transaction() as db:
            raw=db.execute("SELECT payload FROM live_transfer_history").fetchone()[0]
            self.assertNotIn(b"human_confirmed",raw)

    def test_order_identity_stop_and_uncertainty(self):
        with self.assertRaises(Denied):self.add("ringing",1,1)
        with self.assertRaises(Denied):
            append_observation(self.ledger,self.request,"CA"+"d"*32,self.digest,"no_answer","announcement_completed",1)
        self.add("announcement_completed",1)
        with self.assertRaises(Denied):self.add("ringing",3,1)
        self.add("ringing",2,10)
        with self.assertRaises(Denied):self.add("busy",2)
        self.add("uncertain",3)
        with self.assertRaises(Denied):self.add("ringing",4,1)

    def test_stop_and_expiry(self):
        self.add("announcement_completed",1)
        self.ledger.request_end(self.request)
        with self.assertRaises(Denied):self.add("ringing",2,1)
        self.add("stopped",2)
        future=time.time()+86401
        self.assertIsNone(self.ledger.history(now=future)[0]["transfer_status"])
        self.ledger.purge_expired(now=future)
        with self.ledger.transaction() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM live_transfer_history").fetchone()[0],0)
