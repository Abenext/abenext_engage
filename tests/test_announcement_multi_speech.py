import io
import unittest
import wave
from abenext_engage.announcement_manager_policy import defaults
from abenext_engage.announcement_multi_speech import request_for,generate,pcm_to_wav

class MultiSpeechTests(unittest.TestCase):
    def test_review_adapters(self):
        class Response(io.BytesIO):
            status=200
            headers={"Content-Type":"application/octet-stream"}
        for provider,voice,rate in (("OpenAI","alloy",24000),("ElevenLabs","a"*20,16000)):
            s={**defaults(),"locale":"en-US","provider":provider,"voice":voice}
            req,hz=request_for(s,"human_requested","x"*32)
            self.assertEqual(hz,rate)
            self.assertTrue(req.full_url.startswith(("https://api.openai.com/","https://api.elevenlabs.io/")))
            class Opener:
                def open(self,request,timeout):return Response(bytes(rate*2))
            r=generate(s,"human_requested",{"key":"x"*32},opener=Opener())
            self.assertFalse(r["approved"]);self.assertEqual(r["seconds"],1)
            with wave.open(io.BytesIO(r["audio"]),"rb") as w:self.assertEqual(w.getframerate(),8000)
        with self.assertRaises(ValueError):pcm_to_wav(b"x",24000)
