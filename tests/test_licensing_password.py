import json
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock,patch
from abenext_engage import licensing_credentials as c

class LicensingPasswordTests(unittest.TestCase):
    def test_schema_is_hidden_password(self):
        root=Path(__file__).resolve().parents[1]
        p=root/"abenext_engage/abx_engage/doctype/abx_engage_settings/abx_engage_settings.json"
        field=next(f for f in json.loads(p.read_text())["fields"] if f["fieldname"]==c.FIELD)
        self.assertEqual(field["fieldtype"],"Password")
        self.assertTrue(field["hidden"] and field["read_only"] and field["no_copy"])
    def test_fixed_password_storage(self):
        secret="a"*43
        fake=ModuleType("frappe")
        fake.get_meta=Mock(return_value=SimpleNamespace(get_field=lambda n:SimpleNamespace(fieldtype="Password",hidden=1,read_only=1)))
        fake.db=SimpleNamespace(commit=Mock())
        passwords=ModuleType("frappe.utils.password")
        passwords.get_decrypted_password=Mock(side_effect=[None,secret])
        passwords.set_encrypted_password=Mock()
        with patch.dict("sys.modules",{"frappe":fake,"frappe.utils":ModuleType("frappe.utils"),"frappe.utils.password":passwords}):
            c.store_secret(secret)
        passwords.set_encrypted_password.assert_called_once_with(c.DOCTYPE,c.DOCTYPE,secret,c.FIELD)
        fake.db.commit.assert_called_once()
    def test_reject_overwrite(self):
        fake=ModuleType("frappe")
        fake.get_meta=Mock(return_value=SimpleNamespace(get_field=lambda n:SimpleNamespace(fieldtype="Password",hidden=1,read_only=1)))
        passwords=ModuleType("frappe.utils.password")
        passwords.get_decrypted_password=Mock(return_value="a"*43)
        passwords.set_encrypted_password=Mock()
        with patch.dict("sys.modules",{"frappe":fake,"frappe.utils":ModuleType("frappe.utils"),"frappe.utils.password":passwords}):
            with self.assertRaises(PermissionError):c.store_secret("b"*43)
        passwords.set_encrypted_password.assert_not_called()
