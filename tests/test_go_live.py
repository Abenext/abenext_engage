"""The single on/off button never skips an existing approval check."""
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch


class GoLive(unittest.TestCase):
    def setUp(self):
        fake = ModuleType("frappe")
        fake.PermissionError = PermissionError
        fake.whitelist = lambda *a, **k: (lambda fn: fn)
        fake.throw = Mock(side_effect=PermissionError)
        fake.conf = {}
        fake.session = SimpleNamespace(user="Administrator")
        deps = {}
        for name in ("agent_api", "gemini_setup", "provider_credentials", "engage_license_api"):
            deps["abenext_engage." + name] = ModuleType("abenext_engage." + name)
        deps["abenext_engage.agent_api"].require_admin = Mock()
        deps["abenext_engage.gemini_setup"].protected_post = Mock(return_value=True)
        deps["abenext_engage.provider_credentials"].private_dir = Mock()
        self.approve = deps["abenext_engage.engage_license_api"].approve_route = Mock(return_value={"approved": True})
        self.modules = patch.dict(sys.modules, {"frappe": fake, **deps})
        self.modules.start()
        self.addCleanup(self.modules.stop)
        sys.modules.pop("abenext_engage.go_live_api", None)
        import importlib
        self.api = importlib.import_module("abenext_engage.go_live_api")
        self.addCleanup(sys.modules.pop, "abenext_engage.go_live_api", None)

    def state(self, needs=(), digest="d" * 64):
        return patch.object(self.api, "_state", return_value={"needs": list(needs), "digest": digest, "on": False})

    def test_acceptance_is_required(self):
        with self.state():
            for value in (False, 1, "true", None):
                with self.assertRaises(PermissionError):
                    self.api.turn_on("abcdefghij", "d" * 64, value)
        self.approve.assert_not_called()

    def test_missing_item_or_changed_settings_block(self):
        with self.state(needs=[{"text": "Activate your licence."}]):
            self.assertFalse(self.api.turn_on("abcdefghij", "d" * 64, True)["done"])
        with self.state(digest="e" * 64):
            self.assertFalse(self.api.turn_on("abcdefghij", "d" * 64, True)["done"])
        self.approve.assert_not_called()

    def test_ready_setup_uses_existing_approval(self):
        with self.state():
            self.assertTrue(self.api.turn_on("abcdefghij", "d" * 64, True)["done"])
        self.approve.assert_called_once_with("abcdefghij", "d" * 64, "APPROVE_SIGNED_CENTRAL_ROUTE",
                                             consent_accepted=True, charges_accepted=True)

    def test_reason_is_the_true_one_with_the_summary_on(self):
        text = lambda reason: self.api._snapshot_need(ValueError(reason), {"automatic_summary": True})["text"]
        self.assertIn("press Save once", text("Save current live configuration first"))
        self.assertIn("not valid", text("Select an operator-approved Gemini text review model"))
        self.assertNotIn("summary", text("Something else"))


if __name__ == "__main__":
    unittest.main()
