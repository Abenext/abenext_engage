import datetime as dt
import unittest
from abenext_engage.ai_review_policy import payload,draft

class AIReviewTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,1,tzinfo=dt.timezone.utc)
        self.evidence={"carrier_status":"completed","artifact_delete_by_utc":"2026-12-02T00:00:00+00:00","transcript":[{"role":"tester","text":"Blue seven"},{"role":"agent","text":"Noted"}],"call_sid":"PRIVATE","recording":"PRIVATE"}
    def test_minimal_source(self):
        result=payload(self.evidence,"claude-test","English",self.now)
        self.assertIn("tester: Blue seven",result["source"]["content"])
        self.assertNotIn("PRIVATE",str(result))
        self.assertIn("never invent",result["question"])
        self.assertEqual(draft("Test summary"),"Test summary")
    def test_reject_expired_or_unconfirmed(self):
        for changes in ({"carrier_status":"unknown"},{"artifact_delete_by_utc":"2026-11-30T00:00:00+00:00"},{"transcript":[{"role":"agent","text":"Only agent"}]},{"transcript":[{"role":"system","text":"Invalid"}]}):
            with self.assertRaises(ValueError):
                payload({**self.evidence,**changes},"claude-test","English",self.now)
        with self.assertRaises(ValueError):draft("x"*1001)
