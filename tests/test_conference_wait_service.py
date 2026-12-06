import asyncio
import time
import unittest
from unittest.mock import AsyncMock,patch
from urllib.parse import urlencode
from xml.etree.ElementTree import fromstring
from abenext_engage.conference_wait_service import ConferenceWait,HOLD_HASH,WAIT

class Validator:
    def validate(self,url,form,signature):
        return url=="https://example.invalid"+WAIT and signature=="fixture-signed"

class WaitTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ctx={"conference_authorized":True,"waiting_verified":True,"hold_approved":True,
            "hold_hash":HOLD_HASH,"parent_sid":"CA"+"a"*32,"account_sid":"AC"+"b"*32,
            "digest":"c"*64,"room_nonce":"d"*32,"deadline":time.time()+45,
            "public_origin":"https://example.invalid"}
        self.load=AsyncMock(return_value=self.ctx)
        self.stopped=False
        self.service=ConferenceWait("/not-used",self.load,lambda c:Validator(),lambda:self.stopped)
        self.form=urlencode({"AccountSid":self.ctx["account_sid"],"CallSid":self.ctx["parent_sid"]}).encode()
    async def test_wait_and_scoped_asset(self):
        with patch("abenext_engage.conference_wait_service.load_private_wav",return_value=b"fixture") as wav:
            xml=fromstring(await self.service.wait(self.form,"fixture-signed"))
            self.assertTrue(xml.find("Play").text.endswith(self.ctx["room_nonce"]+"/"+HOLD_HASH+".wav"))
            self.assertEqual(xml.find("Redirect").text,"https://example.invalid"+WAIT)
            self.assertEqual(await self.service.audio(self.ctx["room_nonce"],HOLD_HASH+".wav"),b"fixture")
            with self.assertRaises(ValueError):await self.service.audio("f"*32,HOLD_HASH+".wav")
            with self.assertRaises(ValueError):await self.service.wait(self.form,"invalid")
            self.assertEqual(wav.call_count,2)
    async def test_stop_expiry_and_changed_wait_state(self):
        with patch("abenext_engage.conference_wait_service.load_private_wav",return_value=b"fixture"):
            self.load.side_effect=[self.ctx,{**self.ctx,"waiting_verified":False}]
            with self.assertRaises(ValueError):await self.service.wait(self.form,"fixture-signed")
            self.load.side_effect=None
            self.load.return_value={**self.ctx,"deadline":time.time()+2}
            with self.assertRaises(ValueError):await self.service.wait(self.form,"fixture-signed")
            self.load.return_value=self.ctx
            self.stopped=True
            with self.assertRaises(ValueError):await self.service.audio(self.ctx["room_nonce"],HOLD_HASH+".wav")
