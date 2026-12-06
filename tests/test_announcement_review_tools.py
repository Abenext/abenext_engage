import io
import unittest
import wave
from types import SimpleNamespace
from xml.etree.ElementTree import fromstring
from abenext_engage.announcement_manager_policy import defaults
from abenext_engage.announcement_synthesis import build_request,synthesize
from abenext_engage.language_detection import choose,detect,matching_locale

class ReviewTests(unittest.TestCase):
    def settings(self):
        return {**defaults(),"locale":"en-US","provider":"Microsoft Azure","voice":"en-US-JennyNeural"}
    def test_fixed_request_and_escaped_text(self):
        s=self.settings();s["scripts"]["human_requested"]="A & B"
        req=build_request(s,"human_requested","eastus","x"*32)
        self.assertEqual(req.full_url,"https://eastus.tts.speech.microsoft.com/cognitiveservices/v1")
        self.assertEqual(list(fromstring(req.data))[0].text,"A & B")
        for patch in ({"voice":"ur-PK-AsadNeural"},{"provider":"Other"},{"locale":"en"}):
            with self.assertRaises(ValueError):build_request({**s,**patch},"human_requested","eastus","x"*32)
        with self.assertRaises(ValueError):build_request(s,"human_requested","evil.example","x"*32)
    def test_wav_review_only(self):
        out=io.BytesIO()
        with wave.open(out,"wb") as w:
            w.setparams((1,2,8000,0,"NONE","not compressed"));w.writeframes(bytes(16000))
        raw=out.getvalue()
        class Response(io.BytesIO):
            status=200
        class Opener:
            def open(self,request,timeout):return Response(raw)
        r=synthesize(self.settings(),"human_requested","eastus","x"*32,opener=Opener())
        self.assertEqual(r["seconds"],1)
        self.assertFalse(r["approved"])
        self.assertEqual(r["audio"],raw)
        raw=b"bad"
        with self.assertRaises(ValueError):synthesize(self.settings(),"human_requested","eastus","x"*32,opener=Opener())
    def test_detection_ambiguity_and_locale(self):
        self.assertEqual(choose([("ur",.91),("ar",.09)]),"ur")
        self.assertIsNone(choose([("en",.55),("fr",.45)]))
        self.assertIsNone(choose([("en",float("nan")),("fr",.1)]))
        self.assertEqual(detect("Hi")["state"],"uncertain")
        class Detector:
            def compute_language_confidence_values(self,text):
                return [SimpleNamespace(language=SimpleNamespace(iso_code_639_1=SimpleNamespace(name=k)),value=v) for k,v in [("FR",.95),("EN",.05)]]
        self.assertEqual(detect("Bonjour, comment allez-vous?",Detector()),{"language":"fr","state":"detected"})
        self.assertEqual(matching_locale("fr",["en-US","fr-FR"]),"fr-FR")
        self.assertIsNone(matching_locale("fr",["fr-FR","fr-CA"]))
