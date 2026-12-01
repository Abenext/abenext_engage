import base64
import json
import unittest
from media.speech_pair_turn import run
from abenext_engage.speech_pair_policy import validate_pair

PAYLOAD={"claude_key":"dummy-claude-key","claude_model":"claude-test-model","speech_key":"dummy-speech-key","speech_model":"eleven_flash_v2_5","speech_voice":"TestVoice12345","language":"English","greeting":"Hello","instructions":"Be brief","audio":base64.b64encode(b"\0"*3200).decode()}
class Response:
    status=200
    def __init__(self,value):self.value=value
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n):return self.value
class Opener:
    def __init__(self,reply=None):
        self.requests=[]
        self.responses=iter([json.dumps({"text":"Hello"}).encode(),json.dumps(reply or {"stop_reason":"end_turn","content":[{"type":"text","text":"Hi there"}]}).encode(),b"\0"*4800])
    def open(self,request,timeout):
        self.requests.append(request)
        return Response(next(self.responses))
class SpeechPairTests(unittest.TestCase):
    def test_complete_pair(self):
        opener=Opener()
        result=run(PAYLOAD,opener)
        self.assertTrue(result["verified"])
        self.assertEqual(result["input_text"],"Hello")
        self.assertEqual(result["output_text"],"Hi there")
        self.assertEqual(len(opener.requests),3)
        self.assertIn(b"RIFF",opener.requests[0].data)
        request=json.loads(opener.requests[1].data)
        self.assertNotIn("tools",request)
        self.assertIn("Be brief",request["system"])
        self.assertTrue(opener.requests[2].full_url.endswith("output_format=pcm_24000"))
    def test_no_tools(self):
        opener=Opener({"stop_reason":"tool_use","content":[{"type":"tool_use"}]})
        with self.assertRaises(ValueError):run(PAYLOAD,opener)
        self.assertEqual(len(opener.requests),2)
    def test_unsupported_language(self):
        with self.assertRaises(ValueError):run({**PAYLOAD,"language":"Urdu"},Opener())
