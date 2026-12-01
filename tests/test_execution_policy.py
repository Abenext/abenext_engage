import datetime as dt
import unittest
from abenext_engage.execution_policy import allowed,job_id,evaluate,outcome_transition


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,1,12,tzinfo=dt.timezone.utc)
        self.record={"status":"Pending","contact_status":"Active","due_date":"2026-12-01",
                     "due_time":"12:00:00","timezone":"UTC","commitment":""}
        self.rule={"rule_name":"Test","action_type":"Callback","lead_minutes":0,"max_retries":2,"retry_minutes":30,"status":"Draft"}
        self.job={"state":"Scheduled","scheduled_utc":self.now.isoformat(),"attempts":0,
                  "rule_revision":"r","follow_revision":"f"}

    def test_gate_and_identity(self):
        self.assertTrue(allowed("test.local",["frappe","abenext_engage"],"Administrator",1,0))
        self.assertFalse(allowed("abenext.com",["frappe","abenext_engage"],"Administrator",1,0))
        self.assertFalse(allowed("test.local",["frappe","abenext_engage"],"Guest",1,0))
        self.assertEqual(job_id("abcdefghij","0123456789"),job_id("abcdefghij","0123456789"))
        self.assertNotEqual(job_id("abcdefghij","0123456789"),job_id("0123456789","abcdefghij"))

    def test_due_and_retry_limits(self):
        first=evaluate(self.record,self.rule,self.job,self.now,"r","f")
        self.assertEqual(first["state"],"Awaiting outcome")
        self.assertEqual(first["attempts"],1)
        pending={**self.job,**first}
        self.assertEqual(evaluate(self.record,self.rule,pending,self.now,"r","f"),{})
        retry=outcome_transition(self.record,self.rule,pending,self.now,"Busy","r","f")
        self.assertEqual(retry["state"],"Retry scheduled")
        self.assertEqual(evaluate(self.record,self.rule,{**pending,**retry},self.now,"r","f"),{})
        self.assertEqual(outcome_transition(self.record,self.rule,{**pending,"attempts":3},self.now,"Busy","r","f")["state"],"Blocked")
        self.assertEqual(outcome_transition(self.record,self.rule,pending,self.now,"Uncertain","r","f")["state"],"Blocked")

    def test_source_change_and_reminder(self):
        self.assertEqual(evaluate(self.record,self.rule,self.job,self.now,"changed","f")["state"],"Blocked")
        self.assertEqual(evaluate({**self.record,"contact_status":"Inactive"},self.rule,self.job,self.now,"r","f")["state"],"Blocked")
        self.assertEqual(evaluate(self.record,{**self.rule,"action_type":"Reminder"},self.job,self.now,"r","f")["state"],"Completed")
