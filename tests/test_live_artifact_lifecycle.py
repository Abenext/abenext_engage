import tempfile
import unittest
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_phone_policy import defaults

class ArtifactLifecycleTests(unittest.TestCase):
    def test_consent_expiry_and_summary_once(self):
        with tempfile.TemporaryDirectory() as p:
            from abenext_engage.live_artifact_crypto import initialize
            initialize(p)
            l=Ledger(p);s=defaults();s.update(incoming=True,allowed_numbers=["+12025550101"],transcript=True,automatic_summary=True)
            sid="CA"+"a"*32;req="in:"+sid;digest="b"*64
            l.reserve(req,digest,"incoming","+12025550101",s);l.bind(req,sid)
            l.advance_consent(req,sid,digest,1);l.advance_consent(req,sid,digest,2)
            token=l.issue_media(req,sid,digest,required_stage=2);l.claim_media(token,sid,digest)
            l.finish(req,sid,"completed")
            with self.assertRaises(Denied):
                l.reserve("in:CA"+"c"*32,digest,"incoming","+12025550101",s)
            l.close_media(req,200,[{"role":"tester","text":"Hello"}],None,None,True,{})
            self.assertIsNotNone(l.claim_summary(digest,now=100))
            self.assertIsNone(l.claim_summary(digest,now=100))
            self.assertTrue(l.save_summary(req,"Draft",now=100))
            self.assertEqual(l.artifact(req,"summary",now=100),"Draft")
            with self.assertRaises(Denied): l.artifact(req,"summary",now=200)
            self.assertEqual(l.purge_expired(now=200),1)
