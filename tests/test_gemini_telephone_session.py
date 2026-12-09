import asyncio
import json
import unittest
from abenext_engage.gemini_telephone_session import Bridge, self_test, encode, relay, setup, MAX_QUEUE, PLAYOUT_WINDOW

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

    async def test_burst_waits_for_playback_marks(self):
        class BurstAI(FakeAI):
            def __init__(self):
                super().__init__()
                self.remaining=4
            async def recv(self):
                if self.first:
                    return await super().recv()
                if self.remaining:
                    self.remaining-=1
                    return json.dumps({"serverContent":{
                        "modelTurn":{"parts":[{"inlineData":{
                            "mimeType":"audio/pcm;rate=24000",
                            "data":encode(bytes(48000))}}]},
                        "turnComplete":self.remaining==0}})
                await asyncio.Future()

        bridge=Bridge(S)
        class SlowCarrier:
            def __init__(self):
                self.marks=asyncio.Queue()
                self.max_pending=0
                self.acks=0
            async def send_json(self,event):
                self.max_pending=max(self.max_pending,len(bridge.pending))
                if event["event"]=="mark":
                    await self.marks.put(event)
            async def receive_json(self):
                if self.acks==200:
                    return {"event":"stop","streamSid":S}
                event=await self.marks.get()
                await asyncio.sleep(.001)
                self.acks+=1
                return event

        carrier=SlowCarrier()
        result=await relay(carrier,BurstAI(),bridge,{"setup":{}},seconds=5)
        self.assertEqual(result["output_frames"],200)
        self.assertEqual(result["turns"],1)
        self.assertEqual(bridge.acknowledged,200)
        self.assertLessEqual(carrier.max_pending,PLAYOUT_WINDOW)
        self.assertFalse(bridge.pending)

    async def test_missing_playback_ack_times_out(self):
        from unittest.mock import patch
        class BurstAI(FakeAI):
            async def recv(self):
                if self.first:
                    return await super().recv()
                return json.dumps({"serverContent":{"modelTurn":{"parts":[{
                    "inlineData":{"mimeType":"audio/pcm;rate=24000",
                                  "data":encode(bytes(48000))}}]}}})
        class SilentCarrier:
            async def send_json(self,event):
                pass
            async def receive_json(self):
                await asyncio.Future()
        bridge=Bridge(S)
        with patch("abenext_engage.gemini_telephone_session.ACK_TIMEOUT",.05):
            with self.assertRaises(TimeoutError):
                await relay(SilentCarrier(),BurstAI(),bridge,{"setup":{}},seconds=2)
        self.assertEqual(bridge.sent,PLAYOUT_WINDOW)

    async def test_five_minute_relay_requires_local_extension(self):
        for seconds,extended in ((300,False),(301,True)):
            with self.assertRaisesRegex(ValueError,"Invalid deadline"):
                await relay(FakeCarrier(),FakeAI(),Bridge(S),{"setup":{}},
                            seconds=seconds,extended_local=extended)
        from abenext_engage.gemini_telephone_session import MAX_EVENTS, MAX_TURNS
        bridge=Bridge(S)
        result=await relay(FakeCarrier(),FakeAI(),bridge,{"setup":{}},
                           seconds=300,extended_local=True)
        self.assertEqual(result["input_frames"],1)
        self.assertEqual(bridge.max_events,MAX_EVENTS*4)
        self.assertEqual(bridge.max_turns,MAX_TURNS*4)
