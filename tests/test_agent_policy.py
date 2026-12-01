import unittest
from abenext_engage.agent_policy import validate_draft, valid_id


class AgentPolicyTests(unittest.TestCase):
    def test_provider_neutral_draft(self):
        d = validate_draft(" Test agent ", "English + Urdu", "السلام علیکم", "Use fictional data.")
        self.assertEqual(d["agent_name"], "Test agent")
        self.assertEqual(d["status"], "Draft")
        self.assertNotIn("provider", d)

    def test_invalid_drafts(self):
        for args in [("", "English", "Hi", "Test"), ("A", "Unknown", "Hi", "Test"),
                     ("A", "Urdu", "<script>", "Test"), ("A", "English", "Hi", "x"*4001)]:
            with self.assertRaises(ValueError):
                validate_draft(*args)

    def test_id(self):
        self.assertTrue(valid_id("abcdef0123"))
        for x in (None, "../test", "a", "x"*33):
            self.assertFalse(valid_id(x))


    def test_optional_voice_preferences(self):
        args = ("Agent", "English", "Hi", "Test")
        self.assertEqual(validate_draft(*args)["voice_country"], "")
        for country, provider in (("Pakistan", "Zong"), ("United Kingdom", "Twilio"), ("United States", "Twilio")):
            draft = validate_draft(*args, voice_country=country, voice_provider=provider)
            self.assertEqual(draft["voice_provider"], provider)
            self.assertEqual(draft["status"], "Draft")

    def test_other_country_and_provider(self):
        d = validate_draft("Agent", "English", "Hi", "Test", "Other", "Canada", "Other", "Example SIP")
        self.assertEqual(d["custom_country"], "Canada")
        self.assertEqual(d["custom_provider"], "Example SIP")

    def test_invalid_provider_and_missing_custom_label(self):
        args = ("Agent", "English", "Hi", "Test")
        for kw in ({"voice_country":"United States","voice_provider":"Unknown"}, {"voice_country":"Other"},
                   {"voice_country":"Pakistan","voice_provider":"Other"},
                   {"voice_country":["Pakistan"]}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                validate_draft(*args, **kw)

    def test_unused_custom_values_cleared(self):
        d = validate_draft("Agent", "Urdu", "Hi", "Test", "Pakistan", "Canada", "Zong", "Old")
        self.assertEqual(d["custom_country"], "")
        self.assertEqual(d["custom_provider"], "")


    def test_all_providers_independent_of_country(self):
        from abenext_engage.provider_catalog import PROVIDERS
        for country in ("", "Pakistan", "United Kingdom", "United States"):
            for provider in PROVIDERS:
                draft = validate_draft("Agent", "English", "Hi", "Test", voice_country=country,
                                       voice_provider=provider, custom_provider="Example" if provider == "Other" else "")
                self.assertEqual(draft["voice_provider"], provider)
