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

    def test_decline_persists_and_cannot_be_reversed(self):
        self.reserve(1)
        req,sid,digest=self.key(1),self.sid(1),"a"*64
        self.ledger.bind(req,sid)
        now=self.now.timestamp()
        self.assertTrue(self.ledger.decline_consent(req,sid,digest,1,now=now))
        self.ledger=Ledger(self.tmp.name)
        self.assertFalse(self.ledger.decline_consent(req,sid,digest,1,now=now))
        with self.assertRaises(Denied):
            self.ledger.advance_consent(req,sid,digest,1,now=now)
        with self.assertRaises(Denied):
            self.ledger.issue_media(req,sid,digest,now=now)
        with self.assertRaises(Denied):
            self.reserve(2)
        self.assertTrue(self.ledger.finish(req,sid,"completed"))
        self.assertTrue(self.reserve(2)["new"])

    def test_end_request_prevents_consent_and_new_media_ticket(self):
        self.reserve(1)
        req,sid,digest=self.key(1),self.sid(1),"a"*64
        now=self.now.timestamp()
        self.ledger.bind(req,sid)
        self.ledger.request_end(req)
        with self.assertRaises(Denied):
            self.ledger.advance_consent(req,sid,digest,1,now=now)
        self.assertTrue(self.ledger.end_requested(req))
        with self.assertRaises(Denied):
            self.reserve(2)

    def test_end_request_revokes_unclaimed_ticket(self):
        self.reserve(1)
        req,sid,digest=self.key(1),self.sid(1),"a"*64
        now=self.now.timestamp()
        self.ledger.bind(req,sid)
        self.ledger.advance_consent(req,sid,digest,1,now=now)
        ticket=self.ledger.issue_media(req,sid,digest,now=now)
        self.ledger.request_end(req)
        self.ledger=Ledger(self.tmp.name)
        with self.assertRaises(Denied):
            self.ledger.claim_media(ticket,sid,digest,now=now)
        with self.assertRaises(Denied):
            self.reserve(2)
        self.assertTrue(self.ledger.finish(req,sid,"completed"))
        self.assertTrue(self.reserve(2)["new"])
