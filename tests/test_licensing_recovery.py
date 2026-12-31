"""Settings saves keep the licence, and a site can always be activated again."""
import copy
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

from jinja2 import Environment

ROOT = Path(__file__).resolve().parents[1]
CODE = "ABX-ENGA-0000-0000-0000"


class SettingsController(unittest.TestCase):
    def test_validate_excludes_signing_secret_from_password_save(self):
        class Document:
            def __init__(self, values):
                self.values, self.flags = values, SimpleNamespace()

            def get(self, key):
                return self.values.get(key)

            def update(self, values):
                self.values.update(values)

        fake, model, document = (ModuleType(n) for n in ("frappe", "frappe.model", "frappe.model.document"))
        document.Document = Document
        source = (ROOT / "abenext_engage/abx_engage/doctype/abx_engage_settings/abx_engage_settings.py").read_text()
        with patch.dict("sys.modules", {"frappe": fake, "frappe.model": model, "frappe.model.document": document}):
            scope = {}
            exec(compile(source, "abx_engage_settings.py", "exec"), scope)
        doc = scope["ABXEngageSettings"]({"workspace_name": "Example", "default_language": "English", "default_timezone": "UTC"})
        doc.validate()
        self.assertEqual(doc.flags.ignore_save_passwords, ["licensing_signing_secret"])


class Activation(unittest.TestCase):
    def activate(self, stored, has_secret, reply):
        """Run v2_activate against an in-memory state; return (result, saves, requests)."""
        fake = ModuleType("frappe")
        fake.__version__ = "15.0.0"
        fake.PermissionError = PermissionError
        fake.whitelist = lambda *a, **k: (lambda fn: fn)
        fake.session = SimpleNamespace(user="Administrator")
        fake.throw = Mock(side_effect=PermissionError)
        fake.local = SimpleNamespace(site="engage.example.com")
        utils, password = ModuleType("frappe.utils"), ModuleType("frappe.utils.password")
        password.decrypt = password.encrypt = lambda value: value
        saves, requests = [], []

        def request(endpoint, body=None, auth=None):
            requests.append(endpoint)
            if endpoint == "keys":
                return {"keys": []}
            if isinstance(reply, Exception):
                raise reply
            return copy.deepcopy(reply)

        # Modules that bind the stand-in frappe must not leak into other tests.
        import sys
        before = set(sys.modules)
        with patch.dict("sys.modules", {"frappe": fake, "frappe.utils": utils, "frappe.utils.password": password}):
            for name in ("engage_license_api", "gemini_setup", "provider_credentials", "agent_api"):
                sys.modules.pop("abenext_engage." + name, None)
            from abenext_engage import engage_license_api as api, engage_license_client as client, licensing_credentials as creds
            with patch.object(api, "require_admin"), patch.object(api, "protected_post", return_value=True), \
                    patch.object(api, "_v2_lock", nullcontext), patch.object(api, "initialize_v2"), \
                    patch.object(api, "_v2_load", lambda secret=True: copy.deepcopy(stored)), \
                    patch.object(api, "_v2_save", lambda data, replace_secret=False: saves.append((copy.deepcopy(data), replace_secret))), \
                    patch.object(api, "_v2_accept"), patch.object(api, "offline_state", return_value=client.LicenceState("active", None, False, False, 0)), \
                    patch.object(creds, "has_secret", return_value=has_secret), patch.object(creds, "require_password_field"), \
                    patch.object(client, "v2_request", request), patch.object(client, "v2_trusted_keys", return_value={"k": "v"}):
                result = api.v2_activate(CODE)
        for name in set(sys.modules) - before:
            if name.startswith("abenext_engage."):
                sys.modules.pop(name)
        return result, saves, requests

    base = {"installation_id": "3f1c0c5e-6f0e-4a55-9d1f-0d4a4b1f7c11", "last_seen_issued_at": 0, "epoch": 3}
    accepted = {"ok": True, "licence_id": "ABX-LIC-0000000001", "signing_secret": "s" * 64, "entitlement": {}}

    def test_connected_site_is_not_activated_again(self):
        result, saves, requests = self.activate({**self.base, "licence_id": "ABX-LIC-0000000001"}, True, self.accepted)
        self.assertFalse(result["ok"])
        self.assertEqual((saves, requests), ([], []))

    def test_lost_secret_can_be_replaced(self):
        result, saves, _ = self.activate({**self.base, "licence_id": "ABX-LIC-0000000001"}, False, self.accepted)
        self.assertTrue(result["ok"])
        self.assertTrue(saves[-1][1])
        self.assertEqual(saves[-1][0]["epoch"], 3)

    def test_another_licence_starts_its_own_epoch(self):
        _, saves, _ = self.activate({**self.base, "licence_id": "ABX-LIC-0000000009"}, False, self.accepted)
        self.assertEqual(saves[-1][0]["epoch"], 0)

    def test_lost_reply_can_be_tried_again(self):
        result, saves, _ = self.activate(self.base, False, TimeoutError())
        self.assertFalse(result["ok"])
        self.assertTrue(saves[-1][0]["activation_pending"])
        result, _, requests = self.activate(saves[-1][0], False, self.accepted)
        self.assertTrue(result["ok"])
        self.assertIn("activate", requests)

    def test_refused_code_is_explained(self):
        result, saves, _ = self.activate(self.base, False, {"ok": False, "error": {"code": "ACTIVATION_CODE_INVALID"}})
        self.assertIn("new activation code", result["reason"])
        self.assertNotIn("activation_pending", saves[-1][0])


class DashboardStatus(unittest.TestCase):
    def test_saved_status_is_rendered_and_escaped(self):
        card = lambda name: {"name": name, "state": "Saved", "tone": "success"}
        html = Environment().from_string((ROOT / "abenext_engage/templates/engage/workspace.html").read_text()).render(
            workspace_page="dashboard", test_enabled=False, attempts=[],
            engage_status={"voice": card("Telnyx"), "ai": card("Google <Gemini>"), "licence": card("Active"), "live": False,
                           "recording": False, "agents": 2, "badge": {"text": "Live calling off", "url": "/engage_onboarding", "locked": True}})
        for text in ("Telnyx", "Google &lt;Gemini&gt;", "Live calling off", 'href="/engage_onboarding"'):
            self.assertIn(text, html)
        self.assertNotIn("Configuration required", html)


if __name__ == "__main__":
    unittest.main()
