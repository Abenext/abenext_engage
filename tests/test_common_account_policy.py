import unittest
from abenext_engage.common_account_policy import identity,validate
from abenext_engage.provider_catalog import PROVIDERS
from abenext_engage.provider_policy import METHODS

class CommonAccountTests(unittest.TestCase):
    def test_all_catalog_methods(self):
        for provider in PROVIDERS[1:]:
            for method in METHODS:
                if (provider,method)==("Twilio","Voice API"):
                    with self.assertRaises(ValueError):identity({"voice_provider":provider,"connection_type":method})
                else:self.assertEqual(identity({"voice_provider":provider,"connection_type":method})["provider"],provider)
    def test_secret_and_ip(self):
        p={"auth":"credential","account":"test","secret":"fake-key","extra":"","number":"+15550100123"}
        self.assertEqual(validate(p),p)
        with self.assertRaises(ValueError):validate({**p,"secret":""})
        with self.assertRaises(ValueError):validate({**p,"auth":"ip"})
        self.assertEqual(validate({**p,"auth":"ip","secret":""})["auth"],"ip")
        with self.assertRaises(ValueError):validate({**p,"number":"123"})
    def test_identity_change(self):
        a={"voice_provider":"Telnyx","connection_type":"Voice API","api_base_url":"https://example.invalid"}
        self.assertNotEqual(identity(a),identity({**a,"api_base_url":"https://other.invalid"}))
