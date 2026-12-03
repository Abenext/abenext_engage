import unittest
from abenext_engage.live_runtime_policy import port,site_name,locked_health

class RuntimePolicyTests(unittest.TestCase):
    def test_port(self):
        self.assertEqual(port(18765),18765)
        for x in (True,80,65536,"18765"):
            with self.assertRaises(ValueError):port(x)
    def test_site(self):
        for x in ("../other","a..b","site/other",""):
            with self.assertRaises(ValueError):site_name(x)
    def test_locked(self):
        result=locked_health("site.example","0.1.103")
        self.assertFalse(result["live_enabled"])
        self.assertEqual(result["provider_requests"],0)
