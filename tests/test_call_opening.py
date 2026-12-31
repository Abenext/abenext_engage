"""One message, one key: welcome, notice, menu, and an AI that does not start over."""
import json
import re
import unittest
from xml.etree.ElementTree import fromstring
from abenext_engage import call_opening as rules
from abenext_engage.live_call_flow import prompt
from abenext_engage.live_media_service import greeting_prompt, live_setup
from abenext_engage.live_phone_policy import defaults
from abenext_engage.spoken_urdu import voice_for

MENU = [{"digit": "2", "label": "Support", "note": "Ask for the invoice number."}, {"digit": "1", "label": "سیلز", "note": ""}]


def route(language="Urdu", opening=None, **settings):
    return {"public_origin": "https://voice.example.com", "language": language, "voice": "Charon", "model": "gemini-3.8-live",
            "consent_tts_voice": "" if language == "English" else voice_for("Charon"), "greeting": "Welcome to Abenext!", "instructions": "Sell ERP.",
            "company_name": "Abenext", "settings": {**defaults(), "incoming": True, "outgoing": True, "retention_days": 30, **settings},
            "opening": {**rules.EMPTY, **(opening or {})}}


class Opening(unittest.TestCase):
    def says(self, r, direction="incoming"):
        tree = fromstring(prompt(r, direction=direction))
        gathers = tree.findall("Gather")
        self.assertEqual(len(gathers), 2)  # read twice, then the call ends
        self.assertEqual(tree[-1].tag, "Hangup")
        self.assertTrue(gathers[0].get("action").endswith("/engage-live/consent"))
        return gathers[0].findall("Say")

    def test_every_use_is_named_before_the_one_key(self):
        for language in ("English", "Urdu", "English + Urdu"):
            r = route(language, recording=True, transcript=True, automatic_summary=True)
            text = " ".join(x.text for x in self.says(r))
            words = {"English": ("AI assistant", "recording", "transcript", "summary", "30 days", "agree", "hang up")}.get(
                language, ("ए आई", "रिकॉर्डिंग", "तहरीर", "ख़ुलासा", "30 दिन", "रज़ामंदी", "इनकार"))
            for word in words:
                self.assertIn(word, text)

    def test_menu_in_order_and_only_for_incoming(self):
        opening = rules.validate({"incoming": "خوش آمدید", "menu": MENU})
        opening["spoken"] = {"خوش آمدید": "ख़ुश आमदीद", "سیلز": "सेल्स"}
        r = route(opening=opening)
        say, = self.says(r)
        self.assertEqual(say.get("voice"), "Google.hi-IN-Chirp3-HD-Charon")
        self.assertNotRegex(say.text, "[\u0600-\u06ff]")
        self.assertLess(say.text.index("सेल्स के लिए एक"), say.text.index("Support के लिए दो"))
        self.assertNotIn("Support", self.says(r, "outgoing")[0].text)
        self.assertIn("سیلز کے لیے ایک دبائیں", rules.preview(r, "incoming"))
        self.assertEqual(rules.chosen(r, "incoming", "2")["label"], "Support")
        self.assertIsNone(rules.chosen(r, "incoming", "9"))
        self.assertIsNone(rules.chosen(r, "incoming", None))
        self.assertEqual(rules.chosen(r, "outgoing", "1"), {})

    def test_checks(self):
        for bad in ({"menu": MENU[:1]}, {"menu": [MENU[0], MENU[0]]}, {"menu": [{"digit": "0", "label": "x"}, MENU[0]]},
                    {"menu": [{"digit": "1", "label": " "}, MENU[0]]}, {"incoming": "x" * 301}, {"incoming": "<Dial>"}, [], {"menu": "x"}):
            with self.assertRaises(ValueError):
                rules.validate(bad)
        self.assertEqual(rules.saved({"menu": "broken"}), rules.EMPTY)
        self.assertEqual(rules.saved(None), rules.EMPTY)

    def test_longest_outgoing_message_fits_the_carrier(self):
        own = "क" * 300
        r = route("English + Urdu", {"outgoing": own}, recording=True, transcript=True, automatic_summary=True)
        r["company_name"] = "A" * 100
        self.assertLess(len(prompt(r, direction="outgoing")), 4000)

    def test_ai_does_not_introduce_itself_again(self):
        r = {**route(opening={"menu": rules.validate({"menu": MENU})["menu"]}), "picked": ("incoming", {"digit": "2", "label": "Support", "note": "Ask for the invoice number."})}
        setup = live_setup(r)["setup"]
        text = setup["systemInstruction"]["parts"][0]["text"]
        for part in ("SAY EACH THING ONCE", "do not repeat that message", "Ask for the invoice number.", "Sell ERP.", "masculine", "Pakistani Urdu"):
            self.assertIn(part, text)
        self.assertNotIn("Identify yourself as AI at the beginning", text)
        self.assertIn("automaticActivityDetection", setup["realtimeInputConfig"])
        self.assertIn("No greeting", greeting_prompt(r))
        self.assertIn("Support", greeting_prompt(r))
        self.assertIn("follow-up purpose", greeting_prompt({**r, "picked": ("outgoing", {}), "purpose": "Invoice"}))

    def test_special_routes_keep_their_own_wording(self):
        self.assertFalse(rules.one_message({**route(), "commitment_drafts": True}))
        self.assertFalse(rules.one_message({**route(), "public_search": True, "opening": None}))

    def test_spoken_text_is_checked(self):
        from abenext_engage.spoken_text import check, convert

        class Answer:
            def __init__(self, text):
                self.text = text

            def open(self, request, timeout):
                return self

            def __enter__(self):
                return self

            def __exit__(self, *a):
                pass

            def read(self, n):
                return json.dumps({"candidates": [{"content": {"parts": [{"text": self.text}]}}]}).encode()
        self.assertEqual(convert("k" * 30, ["خوش"], Answer('["ख़ुश"]'))["answer"], ["ख़ुश"])
        for bad in ('["a","b"]', '["خوش"]', '[""]', "{}"):
            with self.assertRaises(ValueError):
                convert("k" * 30, ["خوش"], Answer(bad))
        self.assertTrue(re.search("x", check(["x"], 1)[0]))


if __name__ == "__main__":
    unittest.main()
