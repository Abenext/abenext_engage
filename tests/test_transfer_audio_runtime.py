import asyncio
import hashlib
import io
import unittest
import wave
from abenext_engage.live_phone_policy import defaults
from abenext_engage.transfer_consent_assets import approval_digest
from abenext_engage.transfer_audio_runtime import play_hold,urdu_consent,resume_fresh

STREAM="MZ"+"a"*32
def wav():
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(bytes(320))
    return out.getvalue()

class Socket:
    def __init__(self,digit="1"):
        self.q=asyncio.Queue();self.digit=digit
    async def send_json(self,event):
        if event["event"]=="mark":
            await self.q.put(event)
            await self.q.put({"event":"dtmf","streamSid":STREAM,"dtmf":{"digit":self.digit}})
    async def receive_json(self):return await self.q.get()

class AudioTests(unittest.IsolatedAsyncioTestCase):
    async def test_approved_audio_and_explicit_choice(self):
        raw=wav();cfg=defaults()
        self.assertTrue(await play_hold(Socket(),STREAM,raw,hashlib.sha256(raw).hexdigest(),lambda:False))
        for digit,expected in [("1","accepted"),("2","declined"),("0","unconfirmed")]:
            self.assertEqual(await urdu_consent(Socket(digit),STREAM,cfg,1,raw,approval_digest(cfg,1,raw),lambda:False),expected)
        with self.assertRaises(ValueError):
            await urdu_consent(Socket(),STREAM,cfg,1,raw,"0"*64,lambda:False)
    async def test_fresh_resume_gate(self):
        data=dict(group_outcome="busy",bridge_released=True,hold_stopped=True,parent_present=True,
            fresh_authorization=True,remaining_seconds=10,stopped=False)
        calls=[]
        async def load():return dict(data)
        async def start():calls.append(True);return True
        self.assertTrue(await resume_fresh(load,start))
        data["bridge_released"]=False
        self.assertFalse(await resume_fresh(load,start))
        self.assertEqual(calls,[True])
