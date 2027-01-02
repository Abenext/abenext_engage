"""A saved credential is shown only on an explicit protected Administrator request."""
import importlib
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch


class StoredSecret(unittest.TestCase):
    def setUp(self):
        fake = ModuleType("frappe")
        fake.PermissionError = PermissionError
        fake.whitelist = lambda *a, **k: (lambda fn: fn)
        fake.throw = Mock(side_effect=PermissionError)
        fake.session = SimpleNamespace(user="Administrator")
        self.log = fake.logger = Mock()
        setup, agent = ModuleType("abenext_engage.gemini_setup"), ModuleType("abenext_engage.agent_api")
        self.post = setup.protected_post = Mock(return_value=True)
        self.admin = agent.require_admin = Mock()
        modules = patch.dict(sys.modules, {"frappe": fake, "abenext_engage.gemini_setup": setup, "abenext_engage.agent_api": agent})
        modules.start()
        self.addCleanup(modules.stop)
        sys.modules.pop("abenext_engage.stored_secret", None)
        self.api = importlib.import_module("abenext_engage.stored_secret")
        self.addCleanup(sys.modules.pop, "abenext_engage.stored_secret", None)
        self.api.KINDS["twilio"] = self.read = Mock(return_value="top-secret-value")

    def test_needs_protected_request_and_confirmation(self):
        with self.assertRaises(PermissionError):
            self.api.show("twilio", "abcdefghij")
        with self.assertRaises(PermissionError):
            self.api.show("other", "abcdefghij", self.api.CONFIRM)
        self.post.return_value = False
        with self.assertRaises(PermissionError):
            self.api.show("twilio", "abcdefghij", self.api.CONFIRM)
        self.admin.side_effect = PermissionError
        self.post.return_value = True
        with self.assertRaises(PermissionError):
            self.api.show("twilio", "abcdefghij", self.api.CONFIRM)
        self.read.assert_not_called()

    def test_value_is_returned_but_never_logged(self):
        self.assertEqual(self.api.show("twilio", "abcdefghij", self.api.CONFIRM), {"value": "top-secret-value"})
        self.assertNotIn("top-secret-value", str(self.log.mock_calls))
        self.read.side_effect = ValueError("top-secret-value")
        self.assertEqual(self.api.show("twilio", "abcdefghij", self.api.CONFIRM), {"value": None})


if __name__ == "__main__":
    unittest.main()
