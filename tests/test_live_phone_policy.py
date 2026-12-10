import unittest
from abenext_engage.live_phone_policy import defaults,validate,readiness,permits

class LivePhonePolicyTests(unittest.TestCase):
    def test_master_contact_number_requires_active_valid_mobile(self):
        from abenext_engage.live_phone_policy import master_contact_number
        self.assertEqual(master_contact_number({"status":"Active","mobile_number":"+12025550101"}),"+12025550101")
        for row in (None,{},{"status":"Inactive","mobile_number":"+12025550101"},{"status":"Active","mobile_number":"2025550101"},{"status":"Active","mobile_number":""}):
            with self.assertRaises(ValueError):master_contact_number(row)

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
        for k,v in (("daily_calls",True),("max_seconds",86401),("retention_days",0),("allowed_numbers",["+12025550101"]*2),("live_enabled",True)):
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
        p={**defaults(),"max_seconds":86400,"daily_calls":10000,"retention_days":730}
        self.assertEqual(validate(p),p)
        from abenext_engage.live_phone_policy import field_limits
        for field in ("daily_calls","retention_days"):
            with self.assertRaisesRegex(ValueError,field):validate({**p,field:field_limits()[field]["max"]+1})

    def test_distinct_number_lists_not_limited_to_ten(self):
        p={**defaults(),"allowed_numbers":["+1202555"+str(i).zfill(4) for i in range(25)]}
        self.assertEqual(validate(p),p)

    def test_same_draft_preserves_approval_only_when_unchanged(self):
        from abenext_engage.live_phone_policy import same_draft
        p={**defaults(),"outgoing":True,"outgoing_mode":"approved",
           "allowed_numbers":["+12025550101","+12025550102"],"daily_calls":100}
        old={"agent":"agent","route":"fingerprint","settings":p,"revision":"r"}
        self.assertTrue(same_draft(old,"agent","fingerprint",dict(p)))
        self.assertTrue(same_draft(old,"agent","fingerprint",{**p,"allowed_numbers":list(reversed(p["allowed_numbers"]))}))
        self.assertFalse(same_draft(old,"agent","fingerprint",{**p,"daily_calls":99}))
        self.assertFalse(same_draft(old,"agent","other-route",p))
        self.assertFalse(same_draft(old,"other-agent","fingerprint",p))
        self.assertFalse(same_draft(None,"agent","fingerprint",p))
