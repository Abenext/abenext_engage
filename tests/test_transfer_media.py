import asyncio
import hashlib
import io
import unittest
import wave
from abenext_engage.transfer_media import wav_frames,play

S="MZ"+"a"*32
def fixture(rate=8000):
    f=io.BytesIO()
    with wave.open(f,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate)
        w.writeframes(bytes(322))
    return f.getvalue()
def digest(data):return hashlib.sha256(data).hexdigest()

class AudioTests(unittest.TestCase):
    def test_wav_binding(self):
        data=fixture()
        frames=wav_frames(data,digest(data))
        self.assertEqual(tuple(map(len,frames)),(160,160))
        with self.assertRaises(ValueError):wav_frames(data,"0"*64)
        wrong=fixture(24000)
        with self.assertRaises(ValueError):wav_frames(wrong,digest(wrong))

class Carrier:
    def __init__(self,outcome="mark"):
        self.events=asyncio.Queue()
        self.sent=[]
        self.outcome=outcome
    async def send_json(self,event):
        self.sent.append(event)
        if event["event"]=="mark":
            if self.outcome=="mark":
                await self.events.put({"event":"mark","streamSid":S,"mark":{"name":"old"}})
                await self.events.put(event)
            elif self.outcome=="stop":
                await self.events.put({"event":"stop","streamSid":S})
            elif self.outcome=="wrong":
                await self.events.put({**event,"streamSid":"other"})
    async def receive_json(self):
        return await self.events.get()

class PlaybackTests(unittest.IsolatedAsyncioTestCase):
    async def test_matching_ack(self):
        c=Carrier()
        self.assertTrue(await play(c,S,(bytes(160),),lambda:False,timeout=2))
        self.assertEqual([x["event"] for x in c.sent],["media","mark"])
    async def test_stop_or_wrong_stream(self):
        for outcome,exc in (("stop",PermissionError),("wrong",ValueError)):
            c=Carrier(outcome)
            with self.assertRaises(exc):await play(c,S,(bytes(160),),lambda:False,timeout=2)
            self.assertEqual(c.sent[-1]["event"],"clear")
    async def test_timeout_and_stop_switch(self):
        c=Carrier("none")
        with self.assertRaises(TimeoutError):await play(c,S,(bytes(160),),lambda:False,timeout=.4)
        self.assertEqual(c.sent[-1]["event"],"clear")
        c=Carrier()
        with self.assertRaises(PermissionError):await play(c,S,(bytes(160),),lambda:True,timeout=2)
        self.assertNotIn("media",[x["event"] for x in c.sent])

    async def test_stop_at_success_boundary_clears_playback(self):
        c=Carrier()
        # Match the exact final mark, but revoke authorization before play()
        # can publish success. The check in receive() is not sufficient.
        after_mark=0
        def stop():
            nonlocal after_mark
            if any(e["event"]=="mark" for e in c.sent):
                after_mark+=1
                return after_mark>=3
            return False
        with self.assertRaises(PermissionError):
            await play(c,S,(bytes(160),),stop,timeout=2)
        self.assertEqual(c.sent[-1]["event"],"clear")
