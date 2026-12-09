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

    async def test_long_call_resumes_same_carrier_without_duplicate_greeting(self):
        from contextlib import asynccontextmanager
        from abenext_engage.gemini_telephone_session import relay_resumable

        second_ready=asyncio.Event()
        sessions=[]
        class Session(FakeAI):
            def __init__(self,first):
                super().__init__()
                self.first_session=first
                self.messages=iter([
                    {"sessionResumptionUpdate":{"resumable":True,"newHandle":"synthetic-handle"}},
                    {"goAway":{"timeLeft":"20s"}}
                ]) if first else iter([])
            async def recv(self):
                if self.first:
                    result=await super().recv()
                    if not self.first_session:
                        second_ready.set()
                    return result
                event=next(self.messages,None)
                if event is not None:
                    return json.dumps(event)
                await asyncio.Future()

        @asynccontextmanager
        async def open_ai():
            session=Session(not sessions)
            sessions.append(session)
            yield session

        class Carrier:
            def __init__(self):
                self.sent=[]
            async def receive_json(self):
                await second_ready.wait()
                return {"event":"stop","streamSid":S}
            async def send_json(self,event):
                self.sent.append(event)
        carrier=Carrier()
        result=await asyncio.wait_for(relay_resumable(carrier,open_ai,Bridge(S),
                   {"setup":{}},seconds=600,greet=True),2)
        self.assertEqual(len(sessions),2)
        self.assertEqual(sessions[0].sent[0]["setup"]["sessionResumption"],{})
        self.assertEqual(sessions[1].sent[0]["setup"]["sessionResumption"],{"handle":"synthetic-handle"})
        self.assertEqual(sessions[1].sent[0]["setup"]["contextWindowCompression"],{"slidingWindow":{}})
        self.assertEqual(len(sessions[0].sent),2)
        self.assertEqual(len(sessions[1].sent),1)
        self.assertEqual(carrier.sent,[{"event":"clear","streamSid":S}])
        self.assertEqual(result["turns"],0)

    async def test_long_call_goaway_without_handle_fails_closed(self):
        from contextlib import asynccontextmanager
        from abenext_engage.gemini_telephone_session import relay_resumable
        class Session(FakeAI):
            async def recv(self):
                if self.first:
                    return await super().recv()
                return json.dumps({"goAway":{}})
        @asynccontextmanager
        async def open_ai():
            yield Session()
        class Carrier:
            async def receive_json(self):
                await asyncio.Future()
            async def send_json(self,event):
                self.fail("Unexpected carrier output")
        with self.assertRaisesRegex(ValueError,"resumption unavailable"):
            await asyncio.wait_for(relay_resumable(Carrier(),open_ai,Bridge(S),
                                      {"setup":{}},seconds=600),2)

    async def test_accelerated_five_minute_input_and_multiple_turns(self):
        # 15,000 20-ms input frames represent 300 seconds of telephone audio.
        # Synthetic transport test: no actual provider or wall-clock phone call.
        bridge=Bridge(S)
        class LongCarrier:
            def __init__(self):
                self.n=0
                self.ready=asyncio.Event()
            async def receive_json(self):
                if self.n==15000:
                    await self.ready.wait()
                    return {"event":"stop","streamSid":S}
                self.n+=1
                if self.n%100==0:
                    await asyncio.sleep(0)
                return media()
            async def send_json(self,event):
                pass
        carrier=LongCarrier()
        class LongAI(FakeAI):
            def __init__(self):
                super().__init__()
                self.n=0
            async def send(self,event):
                # Do not retain thousands of synthetic audio messages in this fixture.
                if self.first: await super().send(event)
            async def recv(self):
                if self.first:
                    return await super().recv()
                if self.n<20:
                    self.n+=1
                    await asyncio.sleep(0)
                    return '{"serverContent":{"turnComplete":true}}'
                carrier.ready.set()
                await asyncio.Future()
        result=await asyncio.wait_for(relay(carrier,LongAI(),bridge,{"setup":{}},
                           seconds=300,extended_local=True),30)
        self.assertEqual(result["input_frames"],15000)
        self.assertEqual(result["turns"],20)
        self.assertIsNotNone(bridge.setup_latency_ms)

    async def test_latency_metrics_populate_for_audio(self):
        bridge=Bridge(S)
        class VoiceAI(FakeAI):
            async def recv(self):
                if self.first:
                    return await super().recv()
                return json.dumps({"serverContent":{"modelTurn":{"parts":[{"inlineData":{
                    "mimeType":"audio/pcm;rate=24000","data":encode(bytes(960))}}]}}})
        class Carrier:
            def __init__(self):
                self.done=asyncio.Event()
            async def send_json(self,event):
                if event["event"]=="mark":self.done.set()
            async def receive_json(self):
                await self.done.wait()
                return {"event":"stop","streamSid":S}
        await relay(Carrier(),VoiceAI(),bridge,{"setup":{}},seconds=2)
        self.assertGreater(bridge.sent,0)
        self.assertGreaterEqual(bridge.setup_latency_ms,0)
        self.assertGreaterEqual(bridge.first_audio_latency_ms,0)
