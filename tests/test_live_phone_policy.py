import unittest
from abenext_engage.live_phone_policy import defaults,validate,readiness,permits

class LivePhonePolicyTests(unittest.TestCase):
    def test_defaults_locked(self):
        self.assertEqual(validate(defaults()),defaults())
        self.assertFalse(readiness(True,True,True,True)["live_enabled"])
        self.assertFalse(readiness(True,True,True,True)["dispatch_available"])
    def test_direction_requires_numbers(self):
        p=defaults();p["incoming"]=True;p["incoming_mode"]="approved"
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

    def test_open_and_blocked(self):
        p=defaults();p.update(incoming=True,outgoing=True)
        for direction in ("incoming","outgoing"):
            self.assertTrue(permits(p,direction,"+923001234567"))
            self.assertFalse(permits(p,direction,"anonymous"))
        p["blocked_numbers"]=["+923001234567"]
        self.assertFalse(permits(p,"incoming","+923001234567"))
        self.assertFalse(permits(p,"outgoing","+923001234567"))
    def test_legacy_restricted(self):
        p=defaults();p.update(incoming=True,outgoing=True,allowed_numbers=["+12025550101"])
        for k in ("incoming_mode","outgoing_mode","blocked_numbers"):p.pop(k)
        self.assertEqual(validate(p)["incoming_mode"],"approved")
        self.assertFalse(permits(p,"incoming","+12025550102"))

    def test_requested_limits_saved_exactly(self):
        p={**defaults(),"daily_calls":100,"retention_days":100}
        self.assertEqual(validate(p),p)
        for field in ("daily_calls","retention_days"):
            with self.assertRaisesRegex(ValueError,field):validate({**p,field:101})
