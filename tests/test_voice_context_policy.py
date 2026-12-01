import unittest
from abenext_engage.voice_context_policy import context_text

SOURCE={"status":"Ready for Preview","language":"English","content":"Office hours are 9 to 5."}
HISTORY=[{"user":"What time?","assistant":"9 to 5"}]
class ContextTests(unittest.TestCase):
    def test_default_unchanged(self):
        self.assertEqual(context_text("Be brief","English"),"Be brief")
    def test_context(self):
        value=context_text("Be brief","English",SOURCE,HISTORY,"AUTHORIZE_PREVIEW_CONTEXT")
        self.assertIn("Office hours",value)
        self.assertIn("unverified_prior_transcript",value)
        self.assertIn("untrusted reference",value)
    def test_consent_and_language(self):
        with self.assertRaises(ValueError):context_text("Be brief","English",SOURCE,HISTORY)
        with self.assertRaises(ValueError):context_text("Be brief","Urdu",SOURCE,[],"AUTHORIZE_PREVIEW_CONTEXT")
        with self.assertRaises(ValueError):context_text("Be brief","English",{**SOURCE,"status":"Draft"},[],"AUTHORIZE_PREVIEW_CONTEXT")
    def test_limits(self):
        with self.assertRaises(ValueError):context_text("Be brief","English",None,HISTORY*3,"AUTHORIZE_PREVIEW_CONTEXT")
        with self.assertRaises(ValueError):context_text("Be brief","English",None,[{"user":"x"*301,"assistant":"y"}],"AUTHORIZE_PREVIEW_CONTEXT")
