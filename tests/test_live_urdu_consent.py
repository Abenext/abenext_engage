import io
import tempfile
import unittest
import wave
from pathlib import Path
from xml.etree.ElementTree import fromstring
from abenext_engage.live_urdu_consent import validate_audio,checked_file,url_for
from abenext_engage.live_phone_policy import defaults
from abenext_engage.live_call_flow import prompt

class UrduConsentTests(unittest.TestCase):
    def test_hash_bound_audio_and_play(self):
        buf=io.BytesIO()
        with wave.open(buf,"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000)
            w.writeframes(bytes(80000))
        raw=buf.getvalue()
        name="engage-urdu-consent-"+validate_audio(raw)+".wav"
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/name
            p.write_bytes(raw)
            p.chmod(0o644)
            self.assertEqual(checked_file(tmp,name),name)
            p.write_bytes(raw[:-2]+b"xx")
            with self.assertRaises(ValueError):checked_file(tmp,name)
        route={"public_origin":"https://abenext.com","language":"Urdu","consent_language":"Urdu",
               "consent_audio":name,"settings":{**defaults(),"outgoing":True}}
        xml=fromstring(prompt(route))
        self.assertEqual(xml.find("Gather/Play").text,url_for("abenext.com",name))
        self.assertEqual(xml.find("Gather").get("input"),"dtmf")
        self.assertIsNotNone(xml.find("Hangup"))
        self.assertIsNone(xml.find("Gather/Say"))
        with self.assertRaises(ValueError):prompt(route,True)
        # The public file follows the trusted route origin, not a product domain.
        other=fromstring(prompt({**route,"public_origin":"https://customer.example.invalid"}))
        self.assertEqual(other.find("Gather/Play").text,url_for("customer.example.invalid",name))
        self.assertEqual(other.find("Gather").get("action"),"https://customer.example.invalid/engage-live/consent")
        for value in ("https://example.invalid/path","https://evil@example.invalid","http://example.invalid","https://example.invalid?x=1"):
            with self.assertRaises(ValueError):prompt({**route,"public_origin":value})
        for value in ("example.invalid/path","example.invalid?x=1","../example.invalid"):
            with self.assertRaises(ValueError):url_for(value,name)
        with self.assertRaises(ValueError):prompt({**route,"consent_audio":"../../secret.wav"})
