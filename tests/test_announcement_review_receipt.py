import io,tempfile,unittest,wave
from pathlib import Path
from abenext_engage.announcement_manager_policy import defaults
from abenext_engage.announcement_review_receipt import record,save,status

class ReviewReceiptTests(unittest.TestCase):
    def test_exact_audio_and_revision(self):
        out=io.BytesIO()
        with wave.open(out,"wb") as w:
            w.setparams((1,2,8000,0,"NONE","not compressed"));w.writeframes(bytes(16000))
        raw=out.getvalue();agent="a"*12;revision="b"*32;role="human_requested";s=defaults()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);r=record(agent,revision,role,s,raw)
            self.assertFalse(status(p,agent,revision,role,s,raw,str))
            with self.assertRaises(ValueError):save(p,agent,revision,role,s,raw,"0"*64,str,str)
            save(p,agent,revision,role,s,raw,r["sha256"],str,str)
            self.assertTrue(status(p,agent,revision,role,s,raw,str))
            self.assertFalse(status(p,agent,"c"*32,role,s,raw,str))
            self.assertFalse(status(p,agent,revision,role,s,raw[:-2]+b"xx",str))
            self.assertFalse(r["live_enabled"])
