import unittest
from abenext_engage.twilio_setup_policy import permitted,validate,masked

class TwilioSetupTests(unittest.TestCase):
    def test_gate(self):
        self.assertTrue(permitted(["frappe","abenext_engage","erpnext"],"Administrator",1))
        self.assertFalse(permitted(["frappe","abenext_engage"],"Guest",1))
        self.assertFalse(permitted(["frappe","abenext_engage"],"Administrator",True))
        self.assertFalse(permitted(["frappe"],"Administrator",1))
    def test_validation(self):
        data=validate("AC"+"a"*32,"b"*32,"+14155550123")
        self.assertEqual(masked(data["calling_number"]),"••••0123")
        for number in ("123","https://example.invalid","+0012345678"):
            with self.assertRaises(ValueError):
                validate("AC"+"a"*32,"b"*32,number)

    def test_status_never_carries_the_token(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]/"abenext_engage"
        api=(root/"twilio_setup_api.py").read_text()
        summary=api.split("def summary(data):",1)[1].split("@frappe.whitelist",1)[0]
        self.assertIn('"account_sid":data["sid"]',summary)
        self.assertNotIn('data["token"]',summary)
        # The token is loaded by the eye button only and never becomes a field value.
        js=(root/"public/stored_secret.js").read_text()
        self.assertIn("field.placeholder=value",js)
        self.assertNotIn("field.value=",js)
