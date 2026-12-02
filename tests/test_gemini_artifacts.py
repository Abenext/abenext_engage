import unittest
from abenext_engage.gemini_telephone_session import Bridge,setup
from abenext_engage.gemini_policy import MODELS,VOICES
from abenext_engage.gemini_review_policy import review_model

class ArtifactTests(unittest.TestCase):
    def test_consent_and_transcript(self):
        event={"serverContent":{"inputTranscription":{"text":"fictional question"},"outputTranscription":{"text":"fictional answer"},"turnComplete":True}}
        off=Bridge("MZ"+"0"*32)
        off.provider(event)
        self.assertEqual(off.transcript,[])
        on=Bridge("MZ"+"0"*32,retain_transcript=True)
        on.provider(event)
        self.assertEqual(on.transcript,[{"role":"tester","text":"fictional question"},{"role":"agent","text":"fictional answer"}])
    def test_greeting_context(self):
        value=setup(MODELS[0],VOICES[0],"Urdu","Hello","Use fictional data")
        self.assertIn("Hello",value["setup"]["systemInstruction"]["parts"][0]["text"])
        with self.assertRaises(ValueError):
            setup(MODELS[0],VOICES[0],"Urdu","x"*501)
    def test_review_model(self):
        self.assertEqual(review_model("gemini-2.5-flash"),"gemini-2.5-flash")
        with self.assertRaises(ValueError):
            review_model("https://example.invalid")
