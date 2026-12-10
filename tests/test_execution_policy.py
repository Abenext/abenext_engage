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


    def test_live_callback_exact_approval_and_gate(self):
        from abenext_engage.execution_policy import callback_approval,live_job_id,callback_request
        from abenext_engage.live_phone_policy import defaults
        record={**self.record,"name":"abcdefghij","contact":"0123456789",
                "modified":"revision1","subject":"Review printer issue"}
        contact={"name":"0123456789","status":"Active","modified":"revision2","mobile_number":"+12025550101"}
        settings={**defaults(),"outgoing":True,"outgoing_mode":"approved","automatic_greeting":True,
                  "allowed_numbers":["+12025550101"],"max_seconds":300}
        route={"authorized":True,"authorization_mode":"local-owner","callback_dispatch_allowed":True,
               "settings":settings,"digest":"a"*64}
        until=(self.now+dt.timedelta(hours=1)).isoformat()
        plan=callback_approval(record,self.rule,contact,route,until,self.now)
        self.assertEqual(plan["max_attempts"],3)
        self.assertEqual(plan["number"],contact["mobile_number"])
        self.assertEqual(plan["subject"],record["subject"])
        self.assertNotEqual(plan["digest"],callback_approval({**record,"subject":"Different purpose"},self.rule,contact,route,until,self.now)["digest"])
        self.assertNotEqual(plan["digest"],callback_approval(record,self.rule,{**contact,"modified":"revision3"},route,until,self.now)["digest"])
        for changed in ({**route,"authorized":False},{**route,"callback_dispatch_allowed":False},{**route,"authorization_mode":"central"}):
            with self.assertRaises(PermissionError):
                callback_approval(record,self.rule,contact,changed,until,self.now)
        with self.assertRaises(PermissionError):
            callback_approval(record,self.rule,{**contact,"mobile_number":"+12025550102"},route,until,self.now)
        with self.assertRaises(PermissionError):
            callback_approval(record,self.rule,contact,route,(self.now+dt.timedelta(seconds=10)).isoformat(),self.now)
        from abenext_engage.execution_policy import central_callback_until
        central={**route,"authorization_mode":"central","central_callback_entitled":True}
        window=central_callback_until(record,self.rule,central,self.now)
        self.assertEqual(callback_approval(record,self.rule,contact,central,window,self.now)["number"],contact["mobile_number"])
        name=live_job_id(record["name"])
        self.assertNotEqual(name,job_id(record["name"],contact["name"]))
        self.assertEqual(callback_request(name,1),callback_request(name,1))
        self.assertNotEqual(callback_request(name,1),callback_request(name,2))

    def test_live_retry_only_confirmed_busy_or_no_answer(self):
        from abenext_engage.execution_policy import callback_result
        until=(self.now+dt.timedelta(hours=1)).isoformat()
        for outcome in ("busy","no-answer"):
            change=callback_result(outcome,1,self.rule,self.now,until,300)
            self.assertEqual(change["state"],"Retry scheduled")
            self.assertEqual(dt.datetime.fromisoformat(change["scheduled_utc"]),self.now+dt.timedelta(minutes=30))
            self.assertEqual(callback_result(outcome,3,self.rule,self.now,until,300)["state"],"Blocked")
        for outcome in ("failed","canceled","uncertain",None):
            self.assertEqual(callback_result(outcome,1,self.rule,self.now,until,300)["state"],"Blocked")
        self.assertEqual(callback_result("busy",1,self.rule,self.now,(self.now+dt.timedelta(minutes=5)).isoformat(),300)["state"],"Blocked")
        self.assertEqual(callback_result("completed",1,self.rule,self.now,until,300)["state"],"Completed")
