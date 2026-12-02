import base64
import unittest
from media.gemini_voice_turn import audio_events,receive,StageTimeout

class ManualAudioTests(unittest.IsolatedAsyncioTestCase):
    def test_explicit_turn(self):
        pcm=b"\x01\x00"*1700
        events=list(audio_events(pcm))
        self.assertEqual(events[0],{"realtimeInput":{"activityStart":{}}})
        self.assertEqual(events[-1],{"realtimeInput":{"activityEnd":{}}})
        chunks=[x["realtimeInput"]["audio"] for x in events[1:-1]]
        self.assertEqual(b"".join(base64.b64decode(x["data"]) for x in chunks),pcm)
        self.assertTrue(all(x["mimeType"]=="audio/pcm;rate=16000" for x in chunks))
    async def test_timeout_stage(self):
        import asyncio
        class Socket:
            async def recv(self):
                await asyncio.sleep(1)
        with self.assertRaises(StageTimeout) as ctx:
            await receive(Socket(),"setup_timeout",0.001)
        self.assertEqual(ctx.exception.stage,"setup_timeout")
