import unittest
from abenext_engage.queued_call_policy import fingerprint,verify_authorization

class QueuedCallPolicyTests(unittest.TestCase):
    def test_exact_snapshot(self):
        config={"agent":"fictional","direction":"inbound","recording_enabled":False}
        digest=fingerprint(config)
        self.assertTrue(verify_authorization(config,digest,1050,now=1000))
        with self.assertRaises(ValueError):
            verify_authorization({**config,"recording_enabled":True},digest,1050,now=1000)
    def test_deadline(self):
        config={"agent":"fictional"}
        for expiry in (999,1000,1061,float("nan"),True,None):
            with self.assertRaises(ValueError):
                verify_authorization(config,fingerprint(config),expiry,now=1000)
