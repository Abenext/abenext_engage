import json
import unittest

from abenext_engage import business_policy as rules
from abenext_engage import site_chat_policy as chat


class Business(unittest.TestCase):
    good = {"about": " We sell  lamps. ", "offers": "Lamp: PKR 2,500\r\nFan: PKR 9,000", "contact": "", "questions": "", "limits": "No discounts", "people": "Owner: Ahmed Khan",
            "websites": ["https://www.shop.example/about", "shop.example"], "web": True, "learn": True}

    def test_validate(self):
        data = rules.validate(self.good)
        self.assertEqual((data["about"], data["offers"], data["websites"]), ("We sell lamps.", "Lamp: PKR 2,500\nFan: PKR 9,000", ["shop.example"]))
        for bad in ({"about": "x" * 1501}, {"offers": 5}, {"web": 1}, {"learn": None}, {"websites": ["localhost"]}, {"websites": ["a.example"] * 6}):
            with self.assertRaises(ValueError):
                rules.validate({**self.good, **bad})
        self.assertFalse(rules.filled(rules.saved(None)))
        self.assertTrue(rules.filled(data))

    def test_card_reaches_the_ai(self):
        card = rules.card(rules.validate(self.good))
        self.assertNotIn("Questions that", card)
        for text in (chat.instructions("ABC", "English", "", "[]", False, card=card, web=True), chat.call_instructions("ABC", "English", False, "", "[]", False, card=card)):
            self.assertIn("Lamp: PKR 2,500", text)
            self.assertIn("Owner: Ahmed Khan", text)
            self.assertIn("You are not limited to this company", text)
        self.assertIn("use Google Search", chat.instructions("ABC", "English", "", "[]", False, web=True))

    def test_draft(self):
        long = "\n".join("Product %d: PKR 100" % n for n in range(500))
        out = rules.drafted(json.dumps({"about": "We sell lamps.", "offers": long, "questions": ["Q: a", "A: b"], "other": "x"}))
        self.assertLessEqual(len(out["offers"]), 4000)
        self.assertEqual((out["questions"], out["contact"]), ("Q: a\nA: b", ""))
        for bad in ("[]", "{}", "no"):
            with self.assertRaises(ValueError):
                rules.drafted(bad)


if __name__ == "__main__":
    unittest.main()
