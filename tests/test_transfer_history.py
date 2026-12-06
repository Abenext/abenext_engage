import tempfile
import time
import unittest
from pathlib import Path
from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_phone_policy import defaults
from abenext_engage.transfer_history import append_observation, record_callback_evidence, due_callback_reviews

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

    def callback(self,event,sequence,peer="+12025550101"):
        return record_callback_evidence(self.ledger,self.request,self.sid,self.digest,
            "no_answer",sequence,peer,evidence=event)

    def exhausted(self):
        self.add("announcement_completed",1)
        self.add("ringing",2,1)
        self.add("no_answer",3)
        self.add("unavailable",4)

    def test_callback_requires_offer_then_explicit_choice_and_original_peer(self):
        self.exhausted()
        with self.assertRaises(Denied):self.callback("callback_accepted",5)
        with self.assertRaises(Denied):self.add("callback_offer_completed",5)
        with self.assertRaises(Denied):self.callback("callback_offer_completed",5,"+12025550103")
        self.assertTrue(self.callback("callback_offer_completed",5))
        with self.assertRaises(Denied):self.callback("silence",6)
        self.assertTrue(self.callback("callback_accepted",6))
        self.assertFalse(self.callback("callback_accepted",6))
        with self.assertRaises(Denied):self.callback("callback_accepted",6,"+12025550103")
        with self.assertRaises(Denied):self.callback("callback_declined",6)
        row=Ledger(self.ledger.private).history()[0]
        self.assertEqual(row["transfer_status"],"callback_accepted")
        self.assertEqual(row["transfer_attempt_count"],1)
        with self.ledger.transaction() as db:
            payload=db.execute("SELECT payload FROM live_transfer_history").fetchone()[0]
            self.assertNotIn(b"callback_accepted",payload)
            self.assertNotIn(b"+12025550101",payload)

    def test_callback_decline_is_final(self):
        self.exhausted()
        self.callback("callback_offer_completed",5)
        self.assertTrue(self.callback("callback_declined",6))
        with self.assertRaises(Denied):self.callback("callback_accepted",7)

    def test_callback_stop_expiry_or_closed_media_blocks_choice(self):
        self.exhausted()
        self.callback("callback_offer_completed",5)
        with self.ledger.transaction() as db:
            db.execute("UPDATE live_context SET expires=? WHERE request=?",(time.time()-1,self.request))
        with self.assertRaises(Denied):self.callback("callback_accepted",6)
        with self.ledger.transaction() as db:
            db.execute("UPDATE live_context SET expires=?,media_closed=1 WHERE request=?",(time.time()+60,self.request))
        with self.assertRaises(Denied):self.callback("callback_accepted",6)
        with self.ledger.transaction() as db:
            db.execute("UPDATE live_context SET media_closed=0 WHERE request=?",(self.request,))
        self.ledger.request_end(self.request)
        with self.assertRaises(Denied):self.callback("callback_accepted",6)

    def test_scheduled_review_only_after_accepted_offer_and_closed_parent(self):
        self.exhausted()
        due=time.time()+120
        def event(kind,sequence,when=None):
            return record_callback_evidence(self.ledger,self.request,self.sid,self.digest,
                "no_answer",sequence,"+12025550101",evidence=kind,due_at=when)
        self.assertTrue(event("callback_offer_completed",5,due))
        with self.assertRaises(Denied):event("callback_offer_completed",5,due+1)
        with self.assertRaises(Denied):event("callback_accepted",6,due)
        self.assertTrue(event("callback_accepted",6))
        self.assertEqual(self.ledger.history()[0]["callback_due_at"],due)
        self.assertEqual(due_callback_reviews(self.ledger,now=due+1),[])
        self.ledger.finish(self.request,self.sid,"completed")
        self.ledger.close_media(self.request,time.time()+86400,None,None,None,False,{})
        self.assertEqual(due_callback_reviews(self.ledger,now=due-1),[])
        self.assertEqual(due_callback_reviews(self.ledger,now=due+1),
            [{"request":self.request,"due_at":due,"state":"review_due"}])
        self.assertEqual(due_callback_reviews(self.ledger,now=time.time()+86401),[])
