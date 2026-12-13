import datetime as dt
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_phone_policy import defaults

class LiveLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger=Ledger(self.tmp.name)
        self.config=defaults()
        self.config.update(outgoing=True,incoming=True,allowed_numbers=["+12025550101"],daily_calls=2)
        self.now=dt.datetime(2026,12,3,tzinfo=dt.timezone.utc)
    def reserve(self,i,digest="a"*64,now=None):
        return self.ledger.reserve("out:"+format(i,"032x"),digest,"outgoing","+12025550101",self.config,now=now or self.now)
    def key(self,i): return "out:"+format(i,"032x")
    def sid(self,i): return "CA"+format(i,"032x")
    def test_central_claim_required_and_durable(self):
        self.reserve(1)
        with self.assertRaises(Denied):
            self.ledger.require_central_claim(self.key(1),"a"*64)
        with self.assertRaises(Denied):
            self.ledger.mark_central_claim(self.key(1),"b"*64)
        self.ledger.mark_central_claim(self.key(1),"a"*64)
        self.ledger=Ledger(self.tmp.name)
        self.ledger.require_central_claim(self.key(1),"a"*64)
        with self.assertRaises(Denied):
            self.ledger.require_central_claim(self.key(1),"b"*64)
        self.ledger.bind(self.key(1),self.sid(1))
        self.ledger.require_central_claim(self.key(1),"a"*64)
        self.ledger.finish(self.key(1),self.sid(1),"completed")
        with self.assertRaises(Denied):
            self.ledger.require_central_claim(self.key(1),"a"*64)

    def test_duplicate_and_restart(self):
        self.assertTrue(self.reserve(1)["new"])
        self.ledger=Ledger(self.tmp.name)
        self.assertFalse(self.reserve(1)["new"])
        with self.assertRaises(Denied): self.reserve(1,"b"*64)
        with self.assertRaises(Denied): self.reserve(2)
    def test_daily_limit_and_terminal(self):
        for i in (1,2):
            self.reserve(i)
            self.ledger.bind(self.key(i),self.sid(i))
            self.assertTrue(self.ledger.finish(self.key(i),self.sid(i),"completed"))
            self.assertFalse(self.ledger.finish(self.key(i),self.sid(i),"completed"))
        with self.assertRaises(Denied): self.reserve(3)
        self.assertTrue(self.reserve(3,now=self.now+dt.timedelta(days=1))["new"])
    def test_uncertain_blocks_next_day(self):
        self.reserve(1)
        self.ledger.uncertain(self.key(1))
        with self.assertRaises(Denied): self.reserve(2,now=self.now+dt.timedelta(days=1))
        with self.assertRaises(Denied): self.ledger.finish(self.key(1),self.sid(1),"completed")
    def test_concurrent_single_reservation(self):
        def attempt(i):
            try: return self.reserve(i)["new"]
            except Denied: return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(attempt,range(4))),1)
    def test_symlink_denied(self):
        target=Path(self.tmp.name)/"other"
        target.touch()
        self.ledger.path.symlink_to(target)
        with self.assertRaises(Denied): self.reserve(1)

    def test_duplicate_different_peer(self):
        self.reserve(1)
        with self.assertRaises(Denied):
            self.ledger.reserve(self.key(1),"a"*64,"outgoing","+12025550102",self.config,now=self.now)


    def test_callback_purpose_is_encrypted_and_one_use_after_consent(self):
        from abenext_engage.live_artifact_crypto import initialize
        initialize(self.tmp.name)
        self.ledger.reserve(self.key(1),"a"*64,"outgoing","+12025550101",self.config,
                            now=self.now,purpose="Synthetic callback purpose")
        self.assertIsNone(self.ledger.consume_callback_purpose(self.key(1)))
        self.assertNotIn(b"Synthetic callback purpose",self.ledger.path.read_bytes())
        self.ledger.bind(self.key(1),self.sid(1))
        self.ledger.advance_consent(self.key(1),self.sid(1),"a"*64,1,now=self.now.timestamp())
        token=self.ledger.issue_media(self.key(1),self.sid(1),"a"*64,now=self.now.timestamp())
        self.assertIsNone(self.ledger.consume_callback_purpose(self.key(1)))
        self.assertEqual(self.ledger.claim_media(token,self.sid(1),"a"*64,now=self.now.timestamp()),self.key(1))
        self.assertEqual(self.ledger.consume_callback_purpose(self.key(1)),"Synthetic callback purpose")
        self.assertIsNone(self.ledger.consume_callback_purpose(self.key(1)))
        self.ledger.finish(self.key(1),self.sid(1),"completed")
        self.assertEqual(self.ledger.callback_observation(self.key(1)),{"state":"terminal","terminal":"completed"})
        self.assertIsNone(self.ledger.callback_observation(self.key(2)))


    def test_commitment_draft_requires_scope_and_unexpired_evidence(self):
        import json
        from abenext_engage.live_artifact_crypto import initialize
        from abenext_engage.live_commitment_policy import encode_review
        initialize(self.tmp.name)
        self.config.update(transcript=True,automatic_summary=True)
        quote="Yes, call on 2026-12-11 at 15:00 Asia/Karachi about printer setup."
        entries=[{"role":"tester","text":quote}]
        answer=encode_review(json.dumps({"summary":"Agreed callback","commitment":{
            "subject":"Printer setup","due_date":"2026-12-11","due_time":"15:00",
            "timezone":"Asia/Karachi","caller_quote":quote}}),entries)
        now=self.now.timestamp()
        for i,scope in ((1,False),(2,True)):
            self.reserve(i)
            self.ledger.bind(self.key(i),self.sid(i))
            for stage in (1,2):
                self.ledger.advance_consent(self.key(i),self.sid(i),"a"*64,stage,now=now)
            token=self.ledger.issue_media(self.key(i),self.sid(i),"a"*64,required_stage=2,now=now)
            self.ledger.claim_media(token,self.sid(i),"a"*64,now=now)
            self.ledger.close_media(self.key(i),now+3600,entries,None,None,True,{})
            self.ledger.finish(self.key(i),self.sid(i),"completed")
            self.assertEqual(self.ledger.claim_summary("a"*64,now=now)[0],self.key(i))
            self.assertTrue(self.ledger.save_summary(self.key(i),answer,now=now,commitment_scope=scope))
            if not scope:
                with self.assertRaises(Denied):self.ledger.commitment_evidence(self.key(i),now=now)
            else:
                data=self.ledger.commitment_evidence(self.key(i),now=now)
                self.assertEqual(data["draft"]["commitment"]["subject"],"Printer setup")
                self.assertNotIn(quote.encode(),self.ledger.path.read_bytes())
                with self.assertRaises(Denied):self.ledger.commitment_evidence(self.key(i),now=now+3600)
