import importlib
import sys
import types
import unittest
from unittest.mock import Mock, patch


class ConnectionTests(unittest.TestCase):
    def test_link_resolution(self):
        frappe = types.ModuleType("frappe")
        frappe.db = types.SimpleNamespace(exists=Mock(return_value=True),
            get_value=Mock(return_value={"status":"Draft","voice_country":"Pakistan","voice_provider":"Zong"}))
        with patch.dict(sys.modules, {"frappe":frappe}):
            module = importlib.import_module("abenext_engage.agent_connection")
            self.assertEqual(module.resolve_connection("", {"voice_provider":"Twilio"})["voice_provider"], "Twilio")
            linked = module.resolve_connection("abcdef0123", {"voice_provider":"Twilio"})
            self.assertEqual(linked["voice_provider"], "Zong")
            self.assertEqual(linked["provider_connection"], "abcdef0123")
            with self.assertRaises(ValueError):
                module.resolve_connection("../invalid", {})
            frappe.db.get_value.return_value = None
            with self.assertRaises(ValueError):
                module.resolve_connection("abcdef0123", {})
