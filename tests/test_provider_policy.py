import json
import unittest
from pathlib import Path
from abenext_engage.provider_policy import validate_provider, METHODS
from abenext_engage.provider_catalog import PROVIDERS


class ProviderPolicyTests(unittest.TestCase):
    def test_sip_draft(self):
        d = validate_provider("Test SIP", "Pakistan", "Zong", "SIP Trunk",
                              sip_host="sip.example.invalid", sip_port="5061", sip_transport="TLS")
        self.assertEqual(d["status"], "Draft")
        self.assertEqual(d["sip_port"], 5061)
        self.assertEqual(d["api_base_url"], "")

    def test_api_draft(self):
        d = validate_provider("Test API", "United States", "Twilio", "Voice API",
                              api_base_url="https://api.example.invalid/v1", sip_host="old")
        self.assertEqual(d["sip_host"], "")
        self.assertEqual(d["status"], "Draft")

    def test_invalid_inputs(self):
        for kw in ({"sip_host":"user:password@host"}, {"sip_port":"65536"}, {"sip_transport":"invalid"}):
            with self.assertRaises(ValueError):
                validate_provider("Test", "Pakistan", "Zong", "SIP Trunk", **kw)
        for url in ("http://host.invalid", "https://user:password@host.invalid", "https://host.invalid?token=secret"):
            with self.assertRaises(ValueError):
                validate_provider("Test", "United States", "Twilio", "Voice API", api_base_url=url)
        with self.assertRaises(ValueError):
            validate_provider("Test", "United States", "Skype", "Voice API")

    def test_custom_and_schema(self):
        d = validate_provider("Test", "Other", "Other", "Other", "Canada", "Example")
        self.assertEqual(d["custom_provider"], "Example")
        schema = json.loads((Path(__file__).resolve().parents[1] / "abenext_engage/abx_engage/doctype/abx_engage_voice_provider/abx_engage_voice_provider.json").read_text())
        f = {x["fieldname"]: x for x in schema["fields"]}
        self.assertEqual(tuple(f["voice_provider"]["options"].split("\n")), PROVIDERS)
        self.assertEqual(tuple(f["connection_type"]["options"].split("\n")[1:]), METHODS)
        self.assertEqual(schema["permissions"], [])
