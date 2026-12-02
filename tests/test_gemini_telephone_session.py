import asyncio
import json
import unittest
from abenext_engage.gemini_telephone_session import Bridge, self_test, encode, relay, setup, MAX_QUEUE

S="MZ"+"0"*32
def media():
    return {"event":"media","streamSid":S,"media":{"payload":encode(bytes([255])*160)}}

class BridgeTests(unittest.TestCase):
    def test_fixture(self):
        self.assertTrue(self_test()["passed"])
    def test_identity_and_bounds(self):
        b=Bridge(S)
        with self.assertRaises(ValueError):
            b.carrier({**media(),"streamSid":"other"})
        with self.assertRaises(ValueError):
            b.carrier({"event":"media","streamSid":S,"media":{"payload":"!"}})
        with self.assertRaises(ValueError):
            b.provider({"toolCall":{}})
        with self.assertRaises(ValueError):
            b.provider({"goAway":{}})
    def test_ack_and_clear(self):
        b=Bridge(S)
        out=b._frames([bytes(160)])
        b.carrier({"event":"mark","streamSid":S,"mark":{"name":out[1]["mark"]["name"]}})
        self.assertFalse(b.pending)
        with self.assertRaises(ValueError):
            b._frames([bytes(160)]*(MAX_QUEUE+1))
        self.assertIsNone(b.carrier({"event":"dtmf","streamSid":S,"dtmf":{"digit":"0"}}))
    def test_configuration(self):
        from abenext_engage.gemini_policy import MODELS, VOICES
        self.assertEqual(setup(MODELS[0],VOICES[0],"Urdu")["setup"]["model"],"models/"+MODELS[0])
        with self.assertRaises(ValueError):
            setup("arbitrary","Kore","Urdu")

class FakeAI:
    def __init__(self):
        self.sent=[]
        self.first=True
    async def send(self,event):
        self.sent.append(json.loads(event))
    async def recv(self):
        if self.first:
            self.first=False
            return '{"setupComplete":{}}'
        await asyncio.Future()

class FakeCarrier:
    def __init__(self):
        self.events=iter([media(),{"event":"stop","streamSid":S}])
    async def receive_json(self):
        return next(self.events)
    async def send_json(self,event):
        pass

class RelayTests(unittest.IsolatedAsyncioTestCase):
    async def test_setup_audio_stop(self):
        ai=FakeAI()
        result=await relay(FakeCarrier(),ai,Bridge(S),{"setup":{}},seconds=2)
        self.assertEqual(result["input_frames"],1)
        self.assertEqual(len(ai.sent),2)
