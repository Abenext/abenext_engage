import json
import unittest
from abenext_engage.deepgram_turn_policy import settings,validate_configuration
from media.deepgram_voice_turn import dialogue

PAYLOAD={"model":"gpt-4o-mini","voice":"aura-2-thalia-en","language":"English","greeting":"Hello","instructions":"Answer briefly."}

class FakeSocket:
    def __init__(self,events):
        self.events=iter(events)
        self.sent=[]
    async def recv(self):
        event=next(self.events)
        return event if isinstance(event,bytes) else json.dumps(event)
    async def send(self,raw):self.sent.append(raw)

class DeepgramTests(unittest.IsolatedAsyncioTestCase):
    def test_config(self):
        data=settings(PAYLOAD)
        self.assertEqual(data["agent"]["think"]["provider"]["model"],PAYLOAD["model"])
        self.assertEqual(data["agent"]["speak"]["provider"]["model"],PAYLOAD["voice"])
        self.assertEqual(data["audio"]["output"]["sample_rate"],24000)
        self.assertNotIn("functions",data["agent"]["think"])
        with self.assertRaises(ValueError):validate_configuration(PAYLOAD["model"],PAYLOAD["voice"],"Urdu")
    async def test_success(self):
        ws=FakeSocket([{"type":"Welcome"},{"type":"SettingsApplied"},{"type":"ConversationText","role":"user","content":"Hello"},{"type":"ConversationText","role":"assistant","content":"Hi"},b"\0"*4800,{"type":"AgentAudioDone"}])
        result=await dialogue(ws,PAYLOAD,b"\0"*3200)
        self.assertTrue(result["verified"])
        self.assertEqual(result["input_text"],"Hello")
        self.assertEqual(result["output_text"],"Hi")
    async def test_missing_user_turn(self):
        ws=FakeSocket([{"type":"Welcome"},{"type":"SettingsApplied"},b"\0"*4800])
        with self.assertRaises(ValueError):await dialogue(ws,PAYLOAD,b"\0"*3200)
