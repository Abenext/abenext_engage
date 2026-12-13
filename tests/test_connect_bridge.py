import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PATH = Path(__file__).resolve().parents[1] / "abenext_engage/connect_bridge.py"


class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.frappe = types.ModuleType("frappe")
        self.frappe.session = types.SimpleNamespace(user="Administrator")
        self.frappe.PermissionError = PermissionError
        self.frappe.ValidationError = ValueError
        self.frappe.whitelist = lambda **kw: lambda fn: fn
        self.frappe.get_installed_apps = lambda: ["abenext_engage", "abenext_connect"]
        def throw(message, kind):
            raise kind(message)
        self.frappe.throw = throw
        self.customer = types.ModuleType("abenext_connect.customer_api")
        self.customer.customers = lambda: [{"name":"C1","customer_name":"One","enabled":1},
                                          {"name":"C2","customer_name":"Two","enabled":0}]
        self.customer.companies = lambda customer: [{"name":"S1","company_name":"Company","enabled":1}]
        self.channels = types.ModuleType("abenext_connect.communications.api")
        def scoped(scope):
            if scope != "S1":
                raise PermissionError("Wrong scope")
            return [{"name":"CH1","provider":"Twilio WhatsApp","identity":"+12025550101",
                     "revision":1,"provider_verified":False,"secret":"not-for-export",
                     "dispatch_enabled":True}]
        self.channels.channels = scoped
        self.modules = patch.dict(sys.modules, {"frappe":self.frappe,
            "abenext_connect.customer_api":self.customer,
            "abenext_connect.communications.api":self.channels})
        self.modules.start()
        self.addCleanup(self.modules.stop)
        spec = importlib.util.spec_from_file_location("connect_bridge_under_test", PATH)
        self.bridge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.bridge)

    def test_scope_selectors(self):
        self.assertEqual(self.bridge.customers(), [{"name":"C1","label":"One"}])
        self.assertEqual(self.bridge.companies("C1"), [{"name":"S1","label":"Company"}])
        with self.assertRaises(PermissionError):
            self.bridge.companies("C2")

    def test_channel_metadata_never_authorizes_dispatch(self):
        result = self.bridge.channels("S1")
        self.assertTrue(result["available"])
        self.assertFalse(result["dispatch_enabled"])
        self.assertNotIn("secret", result["channels"][0])
        self.assertNotIn("dispatch_enabled", result["channels"][0])
        with self.assertRaises(PermissionError):
            self.bridge.channels("other")

    def test_optional_dependency(self):
        self.frappe.get_installed_apps = lambda: ["abenext_engage"]
        self.assertEqual(self.bridge.customers(), [])
        self.assertEqual(self.bridge.companies("C1"), [])
        self.assertFalse(self.bridge.channels("S1")["available"])

    def test_nonadministrator_denied(self):
        self.frappe.session.user = "Guest"
        for invoke in (self.bridge.customers, lambda: self.bridge.companies("C1"),
                       lambda: self.bridge.channels("S1")):
            with self.assertRaises(PermissionError):
                invoke()

    def test_invalid_scope(self):
        for value in ("", " ", None, "x"*141):
            with self.assertRaises(ValueError):
                self.bridge.channels(value)


if __name__ == "__main__":
    unittest.main()
