import datetime as dt
import json
import unittest
from abenext_engage.live_commitment_policy import encode_review,decode_review,task_ids,task_values,PREFIX

class CommitmentDraftTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,10,9,tzinfo=dt.timezone.utc)
        self.quote="Yes, call about printer setup on 2026-12-11 at 15:00 Asia/Karachi."
        self.item={"subject":"Printer setup","due_date":"2026-12-11","due_time":"15:00",
                   "timezone":"Asia/Karachi","caller_quote":self.quote}
        self.entries=[{"role":"tester","text":self.quote}]
    def answer(self,item):
        return json.dumps({"summary":"Caller discussed printer setup.","commitment":item})
    def test_evidence_bound_task_mapping(self):
        encoded=encode_review(self.answer(self.item),self.entries)
        self.assertTrue(encoded.startswith(PREFIX))
        result=decode_review(encoded,self.entries)
        ids=task_ids("out:"+"a"*32)
        self.assertEqual(ids,task_ids("out:"+"a"*32))
        self.assertNotEqual(ids,task_ids("out:"+"b"*32))
        values=task_values(result["commitment"],"abcdef0123",ids,self.now)
        self.assertNotIn("commitment",values)
        self.assertEqual(values["followup"]["call_review"],ids["review"])
        self.assertEqual(values["followup"]["commitment"],"")
        self.assertEqual(values["review"]["status"],"Reviewed")
        self.assertEqual(values["followup"]["due_time"],"15:00:00")
        self.assertNotIn(self.quote,json.dumps(values))
    def test_missing_or_agent_only_evidence(self):
        for entries in ([],[{"role":"agent","text":self.quote}],[{"role":"tester","text":"No agreed date"}]):
            self.assertFalse(encode_review(self.answer(self.item),entries).startswith(PREFIX))
        self.assertFalse(encode_review(self.answer(None),self.entries).startswith(PREFIX))
    def test_invalid_or_expired_schedule(self):
        for changes in ({"due_date":"tomorrow"},{"due_time":"later"},{"timezone":"invalid-zone"},{"due_time":"25:00"}):
            self.assertFalse(encode_review(self.answer({**self.item,**changes}),self.entries).startswith(PREFIX))
        ids=task_ids("out:"+"a"*32)
        with self.assertRaises(ValueError):
            task_values(self.item,"abcdef0123",ids,self.now+dt.timedelta(days=3))
    def test_untrusted_format(self):
        with self.assertRaises(ValueError):encode_review("not JSON",self.entries)
        with self.assertRaises(ValueError):decode_review("normal summary",self.entries)
        saved=encode_review(self.answer(self.item),self.entries)
        with self.assertRaises(ValueError):decode_review(saved,[{"role":"tester","text":"Different evidence"}])
