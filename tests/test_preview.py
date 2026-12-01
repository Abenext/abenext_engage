import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


class PreviewTests(unittest.TestCase):
    def load_route(self, user="Administrator", apps=None, flag=1, site="engage-test.local"):
        frappe = types.ModuleType("frappe")
        frappe.session = types.SimpleNamespace(user=user)
        frappe.sessions = types.SimpleNamespace(get_csrf_token=Mock(return_value="test-csrf"))
        frappe.conf = {"abenext_engage_e1_test": flag}
        frappe.get_installed_apps = Mock(return_value=apps or ["frappe", "abenext_engage", "erpnext"])
        frappe.get_all = Mock(return_value=[{"status": "Completed"}])
        frappe.local = types.SimpleNamespace(site=site, flags=types.SimpleNamespace())
        frappe.Redirect = type("Redirect", (Exception,), {})
        frappe.PermissionError = PermissionError
        frappe.throw = Mock(side_effect=PermissionError)
        spec = importlib.util.spec_from_file_location("engage_preview", Path(__file__).resolve().parents[1] / "abenext_engage/www/engage.py")
        route = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"frappe": frappe}):
            spec.loader.exec_module(route)
        return route, frappe

    def test_mixed_site_preview_no_evidence(self):
        route, frappe = self.load_route()
        ctx = route.get_context(types.SimpleNamespace())
        self.assertFalse(ctx.test_enabled)
        self.assertEqual(ctx.attempts, [])
        frappe.get_all.assert_not_called()

    def test_isolated_test_evidence(self):
        route, frappe = self.load_route(apps=["frappe", "abenext_engage"])
        ctx = route.get_context(types.SimpleNamespace())
        self.assertTrue(ctx.test_enabled)
        frappe.get_all.assert_called_once()

    def test_guest_and_nonadministrator(self):
        route, frappe = self.load_route(user="Guest")
        with self.assertRaises(frappe.Redirect):
            route.get_context(types.SimpleNamespace())
        frappe.get_all.assert_not_called()
        route, frappe = self.load_route(user="other@example.invalid")
        with self.assertRaises(PermissionError):
            route.get_context(types.SimpleNamespace())
        frappe.get_all.assert_not_called()


    def test_separate_route_controllers_reuse_gate(self):
        import importlib
        route, frappe = self.load_route(user="Guest")
        with patch.dict(sys.modules, {"frappe": frappe, "abenext_engage.www.engage": route}):
            for name in ("engage_providers", "engage_agents", "engage_studio"):
                module = importlib.import_module("abenext_engage.www." + name)
                self.assertIs(module.get_context, route.get_context)
                self.assertEqual(module.no_cache, 1)
                with self.assertRaises(frappe.Redirect):
                    module.get_context(types.SimpleNamespace())

    def test_named_production_site_never_exposes_test_evidence(self):
        route, frappe = self.load_route(apps=["frappe", "abenext_engage"], site="abenext.com")
        ctx = route.get_context(types.SimpleNamespace())
        self.assertFalse(ctx.test_enabled)
        self.assertEqual(ctx.attempts, [])
        frappe.get_all.assert_not_called()
