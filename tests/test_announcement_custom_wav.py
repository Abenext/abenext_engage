import io,tempfile,unittest,wave
from pathlib import Path
from abenext_engage.announcement_custom_wav import store,load,remove,decode

class CustomWavTests(unittest.TestCase):
    def test_private_review_and_stale_revision(self):
        out=io.BytesIO()
        with wave.open(out,"wb") as w:
            w.setparams((1,2,8000,0,"NONE","not compressed"));w.writeframes(bytes(16000))
        raw=out.getvalue()
        agent="a"*12;revision="b"*32;role="human_requested"
        with tempfile.TemporaryDirectory() as tmp:
            r=store(tmp,agent,revision,role,raw)
            self.assertEqual(r["seconds"],1)
            self.assertFalse(r["approved"])
            self.assertEqual(load(tmp,agent,revision,role)[1],raw)
            p=Path(tmp)/"engage-announcement-review"/(agent+"-"+role+".wav")
            self.assertEqual(p.stat().st_mode&0o777,0o600)
            with self.assertRaises(ValueError):load(tmp,agent,"c"*32,role)
            with self.assertRaises(ValueError):remove(tmp,agent,revision,role,"0"*64)
            remove(tmp,agent,revision,role,r["sha256"])
            self.assertFalse(p.exists())
            p.symlink_to(Path(tmp)/"missing")
            with self.assertRaises(OSError):store(tmp,agent,revision,role,raw)
    def test_invalid_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):store(tmp,"a"*12,"b"*32,"human_requested",b"not wav")
        with self.assertRaises(ValueError):decode("A"*500000)
