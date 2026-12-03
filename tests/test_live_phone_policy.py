import unittest
from abenext_engage.live_phone_policy import defaults,validate,readiness

class LivePhonePolicyTests(unittest.TestCase):
    def test_defaults_locked(self):
        self.assertEqual(validate(defaults()),defaults())
        self.assertFalse(readiness(True,True,True,True)["live_enabled"])
        self.assertFalse(readiness(True,True,True,True)["dispatch_available"])
    def test_direction_requires_numbers(self):
        p=defaults();p["incoming"]=True
        with self.assertRaises(ValueError): validate(p)
        p["allowed_numbers"]=["+12025550101"]
        self.assertEqual(validate(p),p)
    def test_summary_requires_transcript(self):
        p=defaults();p["automatic_summary"]=True
        with self.assertRaises(ValueError): validate(p)
        p["transcript"]=True
        self.assertEqual(validate(p),p)
    def test_limits_and_unknown_fields(self):
        for k,v in (("daily_calls",True),("max_seconds",91),("retention_days",0),("allowed_numbers",["+12025550101"]*2),("live_enabled",True)):
            p=defaults();p[k]=v
            with self.assertRaises(ValueError): validate(p)
