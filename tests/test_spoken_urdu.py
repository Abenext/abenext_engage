"""Urdu agents get a complete consent message in a voice the carrier really has."""
import re
import unittest
from xml.etree.ElementTree import fromstring
from abenext_engage.live_call_flow import prompt
from abenext_engage.live_phone_policy import defaults
from abenext_engage.spoken_urdu import AGREE, VOICE


class SpokenUrdu(unittest.TestCase):
    def route(self, language="Urdu", voice=VOICE, **settings):
        return {"public_origin": "https://customer.example.com", "language": language, "consent_tts_voice": voice,
                "settings": {**defaults(), "incoming": True, **settings}}

    def says(self, route, artifacts=False):
        return fromstring(prompt(route, artifacts)).findall("Gather/Say")

    def test_urdu_agent_uses_the_available_voice(self):
        say, = self.says(self.route())
        self.assertEqual((say.get("voice"), say.get("language")), (VOICE, "hi-IN"))
        self.assertIn(AGREE, say.text)
        self.assertNotRegex(say.text, "[\u0600-\u06ff]")  # the voice cannot read Urdu script

    def test_both_languages(self):
        urdu, english = self.says(self.route("English + Urdu"))
        self.assertIn("Press one", english.text)
        self.assertIn(AGREE, urdu.text)

    def test_every_record_is_named(self):
        say, = self.says(self.route(recording=True, transcript=True, automatic_summary=True, retention_days=1), True)
        for part in ("रिकॉर्डिंग", "तहरीर", "ख़ुलासा", " 1 दिन", AGREE):
            self.assertIn(part, say.text)
        only, = self.says(self.route(recording=True), True)
        self.assertNotIn("तहरीर", only.text)

    def test_own_urdu_voice_still_reads_urdu_script(self):
        say, = self.says(self.route(voice="Own.ur-PK-Voice"))
        self.assertTrue(re.search("[\u0600-\u06ff]", say.text))
        self.assertIsNone(say.get("language"))


if __name__ == "__main__":
    unittest.main()
