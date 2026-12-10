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

    def test_saved_identifier_display_does_not_reveal_token(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]/"abenext_engage"
        api=(root/"twilio_setup_api.py").read_text()
        self.assertIn('"calling_number":data["calling_number"]',api)
        reveal=api.split("def reveal_account_sid(name):",1)[1].split("@frappe.whitelist",1)[0]
        self.assertIn("gate()",reveal)
        self.assertIn("protected_post()",reveal)
        self.assertIn('return {"account_sid":load(name)["sid"]}',reveal)
        self.assertNotIn('["token"]',reveal)
        self.assertIn("sidField.placeholder=d.account_sid",(root/"public/twilio_account.js").read_text())
