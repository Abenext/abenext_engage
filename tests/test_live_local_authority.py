import datetime as dt
import unittest
from abenext_engage.live_phone_policy import defaults
from abenext_engage.live_local_authority import authority, authorize, scope

class StandaloneAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
        self.end = (self.now + dt.timedelta(minutes=30)).isoformat()
        self.settings = {**defaults(), "outgoing": True, "outgoing_mode": "approved",
                         "allowed_numbers": ["+12025550101"], "daily_calls": 1}
        self.digest = "a" * 64

    def check(self, site="abenext.com", settings=None, digest=None, until=None):
        return authorize(site, self.settings if settings is None else settings, self.digest,
                         self.digest if digest is None else digest, self.end if until is None else until,
                         now=self.now)

    def test_explicit_authority_and_lease(self):
        self.assertEqual(authority(None), "central")
        self.assertEqual(authority("central"), "central")
        self.assertEqual(authority("local-owner"), "local-owner")
        with self.assertRaises(PermissionError):
            authority("anything-else")
        self.assertEqual(self.check(), self.now.timestamp() + 120)
        short = self.now + dt.timedelta(seconds=30)
        self.assertEqual(self.check(until=short.isoformat()), short.timestamp())

    def test_saved_daily_budget_is_supported(self):
        for n in (1,2,20,100,10000):
            s={**self.settings,"daily_calls":n,"retention_days":100}
            self.assertEqual(scope("abenext.com",s)["daily_calls"],n)
            self.assertEqual(self.check(settings=s),self.now.timestamp()+120)

    def test_five_minute_local_duration(self):
        s={**self.settings,"max_seconds":300}
        self.assertEqual(scope("abenext.com",s)["max_seconds"],300)
        self.assertEqual(self.check(settings=s),self.now.timestamp()+120)
        self.assertEqual(scope("abenext.com",{**s,"max_seconds":86400})["max_seconds"],86400)
        with self.assertRaises(ValueError):
            self.check(settings={**s,"max_seconds":86401})

    def test_wrong_site_route_expiry_and_scope_denied(self):
        with self.assertRaises(PermissionError):
            self.check(site="customer.example.invalid")
        with self.assertRaises(PermissionError):
            self.check(digest="b" * 64)
        for end in (self.now, self.now + dt.timedelta(hours=3), self.now.replace(tzinfo=None)):
            with self.assertRaises(PermissionError):
                self.check(until=end.isoformat())
        for change in ({"incoming": True}, {"outgoing": False}, {"outgoing_mode": "manual"},
                       {"allowed_numbers": ["+12025550101", "+12025550102"]},
                       {"recording": True}, {"transcript": True},
                       {"transcript": True, "automatic_summary": True}):
            with self.assertRaises(PermissionError):
                self.check(settings={**self.settings, **change})
        with self.assertRaises(ValueError):
            scope("abenext.com", {**self.settings, "blocked_numbers": self.settings["allowed_numbers"]})

    def test_english_disclosure_does_not_change_urdu_agent_language(self):
        from abenext_engage.live_call_flow import prompt
        route={"settings":self.settings,"public_origin":"https://abenext.com",
               "language":"Urdu","consent_language":"English","consent_tts_voice":""}
        body=prompt(route)
        self.assertIn("automated AI assistant",body)
        self.assertIn("Press one",body)
        self.assertEqual(route["language"],"Urdu")
        with self.assertRaises(ValueError):
            prompt({k:v for k,v in route.items() if k!="consent_language"})


    def test_renewal_after_expiry_only(self):
        from abenext_engage.live_local_authority import renewal_until
        expected=(self.now+dt.timedelta(minutes=90)).isoformat()
        self.assertEqual(renewal_until(None,self.now),expected)
        self.assertEqual(renewal_until(self.now.isoformat(),self.now),expected)
        self.assertEqual(renewal_until((self.now-dt.timedelta(minutes=1)).isoformat(),self.now),expected)
        with self.assertRaises(PermissionError):
            renewal_until(self.end,self.now)
        with self.assertRaises(ValueError):
            renewal_until("invalid",self.now)
        with self.assertRaises(ValueError):
            renewal_until(None,self.now.replace(tzinfo=None))
