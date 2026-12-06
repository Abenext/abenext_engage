import unittest
from abenext_engage.announcement_manager_policy import defaults,validate,template,ROLES

class AnnouncementManagerTests(unittest.TestCase):
    def test_english_default_and_independent_drafts(self):
        d=defaults()
        self.assertEqual(validate(d),d)
        d["scripts"]["human_requested"]="Changed"
        self.assertNotEqual(defaults(),d)
    def test_international_preferences_not_live_authorization(self):
        for country,locale in (("AE","ar-AE"),("DE","de-DE"),("JP","ja-JP"),("TW","zh-Hant-TW"),("PK","ur-PK")):
            d={**defaults(),"country":country,"locale":locale,"provider":"Microsoft Azure","voice":"review voice","scripts":dict.fromkeys(ROLES,"Reviewed text")}
            self.assertEqual(validate(d),d)
            self.assertNotIn("live_enabled",validate(d))
    def test_invalid_and_unreviewed(self):
        for patch in ({"locale":"https://example.invalid"},{"country":"Pakistan"},{"provider":"https://example.invalid"},{"voice":"<script>"},{"scripts":{}},{"approved":True},{"locale":"en_US"}):
            with self.assertRaises(ValueError):validate({**defaults(),**patch})
        with self.assertRaises(ValueError):validate({**defaults(),"scripts":template("ar-SA")})
    def test_urdu_optional(self):
        self.assertEqual(set(template("ur-PK")),set(ROLES))
        self.assertNotEqual(template("ur-PK"),template("en"))
        self.assertEqual(template("fr-FR"),dict.fromkeys(ROLES,""))
