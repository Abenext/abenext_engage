import asyncio
import io
import unittest
import wave
from unittest.mock import AsyncMock,patch
from abenext_engage.transfer_escalation import Advisory,approval_digest,validate_bundle,confirm
from abenext_engage.gemini_telephone_session import Bridge

S="MZ"+"0"*32
def bundle():
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(bytes(320))
    raw=out.getvalue();reasons=["unrecognized","complex_query","no_answer"]
    return {"triggers":reasons,"failed_attempts":2,"audio":raw,
        "approval_digest":approval_digest("English",reasons,2,raw)}

class AdvisoryTests(unittest.TestCase):
    def test_repeat_and_reset(self):
        a=Advisory(["unrecognized"],2)
        self.assertIsNone(a.turn("I did not understand your question"))
        self.assertIsNone(a.turn("An ordinary reply"))
        self.assertIsNone(a.turn("I did not understand your question"))
        self.assertEqual(a.turn("I did not understand your question"),"unrecognized")
        self.assertIsNone(a.turn("This is a complex question"))
    def test_model_advice_never_direct_transfer(self):
        b=Bridge(S);b.advisory=Advisory(["complex_query"],2)
        b.provider({"serverContent":{"outputTranscription":{"text":"This is a complex question"},"turnComplete":True}})
        self.assertEqual(b.suggested_reason,"complex_query")
        self.assertFalse(b.transfer_requested)
        b.carrier({"event":"dtmf","streamSid":S,"dtmf":{"digit":"0"}})
        self.assertIsNone(b.suggested_reason)
        self.assertTrue(b.carrier_ended)
    def test_exact_bundle(self):
        data=bundle()
        self.assertEqual(len(validate_bundle(data,"English")["frames"]),1)
        with self.assertRaises(ValueError):validate_bundle({**data,"failed_attempts":3},"English")
        with self.assertRaises(ValueError):validate_bundle(data,"Urdu")

class ConfirmationTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_post_playback_digit(self):
        ws=AsyncMock()
        for digit,result in (("1","accepted"),("2","declined"),("0","stopped")):
            ws.receive_json.return_value={"event":"dtmf","streamSid":S,"dtmf":{"digit":digit}}
            with patch("abenext_engage.transfer_escalation.play",new_callable=AsyncMock,return_value=True):
                self.assertEqual(await confirm(ws,S,(b"x"*160,),lambda:False,asyncio.get_running_loop().time()+30),result)
        with patch("abenext_engage.transfer_escalation.play",new_callable=AsyncMock,return_value=False):
            self.assertEqual(await confirm(ws,S,(b"x"*160,),lambda:False,asyncio.get_running_loop().time()+30),"stopped")
