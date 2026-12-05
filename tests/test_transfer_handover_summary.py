import unittest
from abenext_engage.transfer_handover_summary import draft

class HandoverSummaryTests(unittest.TestCase):
    def test_status_only_default(self):
        d=draft("no_answer")
        self.assertIsNone(d["summary"])
        self.assertTrue(d["requires_review"])
    def test_optional_summary_scope(self):
        with self.assertRaises(PermissionError):draft("no_answer","Customer asked about delivery")
        self.assertEqual(draft("no_answer","Customer asked about delivery",summary_authorized=True)["summary"],"Customer asked about delivery")
        with self.assertRaises(ValueError):draft("no_answer","x"*1001,summary_authorized=True)
        with self.assertRaises(ValueError):draft("unknown")
