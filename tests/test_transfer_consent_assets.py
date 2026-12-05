import hashlib
import io
import unittest
import wave
from abenext_engage.live_phone_policy import defaults
from abenext_engage.transfer_consent_assets import approval_digest,consent_frames,hold_frames,keypad_choice,urdu_text

def audio():
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(bytes(320))
    return out.getvalue()

class AssetTests(unittest.TestCase):
    def test_exact_disclosure_binding(self):
        settings={**defaults(),"recording":True}
        raw=audio()
        digest=approval_digest(settings,2,raw)
        self.assertIn("ریکارڈنگ",urdu_text(settings,2))
        self.assertEqual(len(consent_frames(settings,2,raw,digest)),1)
        with self.assertRaises(ValueError):consent_frames({**settings,"retention_days":2},2,raw,digest)
        with self.assertRaises(ValueError):consent_frames(settings,1,raw,digest)
        with self.assertRaises(ValueError):consent_frames(settings,2,raw+b"x",digest)
        self.assertEqual(len(hold_frames(raw,hashlib.sha256(raw).hexdigest())),1)
    def test_explicit_choice(self):
        self.assertEqual(keypad_choice(1,"1",playback_confirmed=True,stopped=False),"accepted")
        self.assertEqual(keypad_choice(2,"",playback_confirmed=True,stopped=False),"declined")
        self.assertEqual(keypad_choice(2,"1",playback_confirmed=False,stopped=False),"unconfirmed")
        self.assertEqual(keypad_choice(2,"1",playback_confirmed=True,stopped=True),"unconfirmed")
