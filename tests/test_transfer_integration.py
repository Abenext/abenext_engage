"""Exercise real media framing, coordinator, encrypted history and summary together.

External carrier events and route approval are synthetic fixtures only.
No real destination can be contacted; no production adapter is installed.
"""
import asyncio
import hashlib
import io
import tempfile
import unittest
import wave
from pathlib import Path

from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_call_ledger import Ledger
from abenext_engage.live_phone_policy import defaults as phone_defaults
from abenext_engage.transfer_draft_policy import defaults
from abenext_engage.transfer_coordinator import coordinate
from abenext_engage.transfer_history import append_observation
from abenext_engage.transfer_media import wav_frames,play
from abenext_engage.transfer_handover_summary import draft

STREAM="MZ"+"a"*32
REQUEST="out:"+"a"*32
SID="CA"+"b"*32
DIGEST="c"*64
SETTINGS={**defaults(),"enabled":True,"ring_timeout":10,"destinations":[
    {"kind":"mobile","label":"Support","destination":"+12025550101"},
    {"kind":"sip","label":"Desk","destination":"desk-1"}]}

def frames():
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000)
        w.writeframes(bytes(320))
    raw=out.getvalue()
    return wav_frames(raw,hashlib.sha256(raw).hexdigest())

class Socket:
    def __init__(self,ack=True):
        self.ack=ack
        self.q=asyncio.Queue()
        self.sent=[]
    async def send_json(self,event):
        self.sent.append(event)
        if self.ack and event["event"]=="mark":
            await self.q.put(event)
    async def receive_json(self):return await self.q.get()

class Fixture:
    def __init__(self,ledger,outcomes,ack=True):
        self.ledger=ledger
        self.outcomes=iter(outcomes)
        self.socket=Socket(ack)
        self.seq=0
        self.trace=[]
        self.stop=False
        self.hold=False
        self.paused=False
        self.released=False
        self.cancelled=False
    def stopped(self):return self.stop
    async def authorize(self):return not self.stop
    async def pause_ai(self):
        self.paused=True
        return True
    async def announce(self,reason):
        self.trace.append("announce")
        return await play(self.socket,STREAM,frames(),self.stopped,timeout=1)
    async def start_hold(self):
        if not self.paused or self.hold:return False
        self.hold=True
        self.trace.append("hold")
        # Same approved-asset playback primitive with a separate fixture mark.
        return await play(self.socket,STREAM,frames(),self.stopped,timeout=1)
    async def stop_hold(self):
        self.trace.append("hold_end")
        self.hold=False
        return True
    async def record(self,event,size):
        self.seq+=1
        return await asyncio.to_thread(append_observation,self.ledger,REQUEST,SID,DIGEST,
            "human_requested",event,self.seq,size)
    async def attempt(self,group):
        if not self.hold:raise RuntimeError("No hold ownership")
        self.trace.append(("attempt",group))
        result=next(self.outcomes)
        if result=="stall":
            try:await asyncio.Future()
            finally:self.cancelled=True
        return result
    async def release(self):
        self.trace.append("release")
        self.released=not self.hold
        return self.released
    async def resume_ai(self):
        self.trace.append("resume")
        return self.released and self.paused and not self.stop
    async def quarantine(self):
        self.trace.append("quarantine")
        return True

class IntegrationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        private=Path(tmp.name)
        initialize(private)
        self.ledger=Ledger(private)
        options={**phone_defaults(),"outgoing":True}
        self.ledger.reserve(REQUEST,DIGEST,"outgoing","+12025550103",options)
        self.ledger.bind(REQUEST,SID)
        self.ledger.archive_route({"authorized":True,"digest":DIGEST,
            "account_sid":"AC"+"e"*32,"auth_token":"synthetic-fixture",
            "calling_number":"+12025550102","settings":options,
            "public_origin":"https://example.invalid"})
        self.ledger.advance_consent(REQUEST,SID,DIGEST,1)
        ticket=self.ledger.issue_media(REQUEST,SID,DIGEST)
        self.ledger.claim_media(ticket,SID,DIGEST)
    async def run_case(self,a):
        return await coordinate(a,SETTINGS,"human_requested",remaining_seconds=90,leg_limit=2)
    async def test_fallback_resume_real_history_and_playback(self):
        a=Fixture(self.ledger,("busy","no_answer"))
        result=await self.run_case(a)
        self.assertEqual(result,{"status":"ai_resumed","attempt_count":2,"callback_offer":True})
        self.assertEqual(a.trace,["announce","hold",("attempt",(0,)),"hold_end",
            "hold",("attempt",(1,)),"hold_end","release","resume"])
        row=Ledger(self.ledger.private).history()[0]
        self.assertEqual(row["transfer_status"],"unavailable")
        self.assertEqual(row["transfer_attempt_count"],2)
        self.assertEqual(len([x for x in a.socket.sent if x["event"]=="mark"]),3)
        self.assertIsNone(draft("human_requested")["summary"])
    async def test_human_confirmed_no_resume(self):
        a=Fixture(self.ledger,("human_confirmed",))
        self.assertEqual((await self.run_case(a))["status"],"human_confirmed")
        self.assertEqual(self.ledger.history()[0]["transfer_status"],"human_confirmed")
        self.assertNotIn("resume",a.trace)
    async def test_no_announcement_ack_no_transfer(self):
        a=Fixture(self.ledger,(),ack=False)
        self.assertEqual((await self.run_case(a))["status"],"uncertain")
        self.assertIsNone(self.ledger.history()[0]["transfer_status"])
        self.assertEqual(a.trace,["announce","quarantine"])
    async def test_stop_cancels_inflight_attempt_no_resume(self):
        a=Fixture(self.ledger,("stall",))
        async def stop():
            while ("attempt",(0,)) not in a.trace:await asyncio.sleep(.01)
            a.stop=True
        task=asyncio.create_task(stop())
        try:
            result=await asyncio.wait_for(self.run_case(a),5)
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)
        self.assertEqual(result["status"],"uncertain")
        self.assertTrue(a.cancelled)
        self.assertIn("quarantine",a.trace)
        self.assertNotIn("resume",a.trace)
        # The pre-dispatch reservation remains durable, not falsely completed.
        self.assertEqual(self.ledger.history()[0]["transfer_status"],"ringing")
