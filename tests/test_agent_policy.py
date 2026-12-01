import unittest
from abenext_engage.agent_policy import validate_draft, valid_id


class AgentPolicyTests(unittest.TestCase):
    def test_provider_neutral_draft(self):
        d = validate_draft(" Test agent ", "English + Urdu", "السلام علیکم", "Use fictional data.")
        self.assertEqual(d["agent_name"], "Test agent")
        self.assertEqual(d["status"], "Draft")
        self.assertNotIn("provider", d)

    def test_invalid_drafts(self):
        for args in [("", "English", "Hi", "Test"), ("A", "Unknown", "Hi", "Test"),
                     ("A", "Urdu", "<script>", "Test"), ("A", "English", "Hi", "x"*4001)]:
            with self.assertRaises(ValueError):
                validate_draft(*args)

    def test_id(self):
        self.assertTrue(valid_id("abcdef0123"))
        for x in (None, "../test", "a", "x"*33):
            self.assertFalse(valid_id(x))
