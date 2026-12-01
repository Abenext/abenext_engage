import datetime as dt
import unittest
from abenext_engage.e3_policy import validate_rule, preview, due_utc


class E3Tests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime(2026, 12, 1, 10, tzinfo=dt.timezone.utc)
        self.record = {"status":"Pending","contact_status":"Active","due_date":"2026-12-01",
                       "due_time":"15:30:00","timezone":"Asia/Karachi"}
        self.rule = {"rule_name":"Test","action_type":"Callback","lead_minutes":0,
                     "max_retries":2,"retry_minutes":30,"status":"Draft"}

    def test_due_and_timezone(self):
        self.assertEqual(preview(self.record,self.rule,self.now)["scheduled_utc"],"2026-12-01T10:30:00+00:00")
        self.assertEqual(preview(self.record,self.rule,self.now)["state"],"Scheduled")
        self.assertEqual(preview(self.record,self.rule,self.now+dt.timedelta(hours=1))["state"],"Due")

    def test_reminder_lead(self):
        rule={**self.rule,"action_type":"Reminder","lead_minutes":60}
        self.assertEqual(preview(self.record,rule,self.now)["scheduled_utc"],"2026-12-01T09:30:00+00:00")
        self.assertEqual(validate_rule(rule)["max_retries"],0)
        self.assertEqual(preview(self.record,rule,self.now,"Busy")["state"],"Blocked")

    def test_retry_limits_and_uncertainty(self):
        self.assertEqual(preview(self.record,self.rule,self.now,"No answer",1)["state"],"Retry planned")
        for outcome,used in (("Busy",2),("Uncertain",0),("Failed",0),("Declined",0),("Completed",0),("Cancelled",0)):
            self.assertEqual(preview(self.record,self.rule,self.now,outcome,used)["state"],"Blocked")

    def test_blocked_records(self):
        for changes in ({"status":"Completed"},{"contact_status":"Inactive"},{"commitment":"abc","commitment_status":"Fulfilled"}):
            self.assertEqual(preview({**self.record,**changes},self.rule,self.now)["state"],"Blocked")
        self.assertEqual(preview(self.record,{**self.rule,"status":"Paused"},self.now)["state"],"Blocked")

    def test_validation(self):
        for changes in ({"max_retries":6},{"retry_minutes":0},{"status":"Active"},{"lead_minutes":-1,"action_type":"Reminder"}):
            with self.assertRaises(ValueError):
                validate_rule({**self.rule,**changes})

    def test_frappe_time_normalization(self):
        self.assertEqual(due_utc({**self.record,"due_time":dt.timedelta(hours=9)}).hour,4)
        self.assertEqual(due_utc({**self.record,"due_time":"9:00:00"}).hour,4)
