import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import urlencode
from xml.etree.ElementTree import fromstring
from twilio.request_validator import RequestValidator
from abenext_engage.telephone_test_runtime import TestRuntime
from abenext_engage.telephone_paths import LIVE,TEST
from abenext_engage.live_call_ledger import Denied

class TestRuntimeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.private=Path(tmp.name)
        self.validator=RequestValidator("fictional")
        self.route={"public_origin":"https://voice.example.invalid","account_sid":"AC"+"a"*32,
                    "calling_number":"+12025550101","language":"English","model":"unused","voice":"Charon"}
        self.plan={"number":"+12025550102","direction":"incoming","seconds":30,"greeting":True,
                   "recording":False,"transcript":False,"summary":False,"artifact_consent":False}
        self.now=time.time()
        self.approval={"confirmation":"AUTHORIZE_ONE_FICTIONAL_TELEPHONE_TEST","expires":self.now+180,"route_fingerprint":"a"*64}
        self.sid="CA"+"b"*32
        self.form={"AccountSid":self.route["account_sid"],"CallSid":self.sid,"Direction":"inbound","From":self.plan["number"],"To":self.route["calling_number"]}
    def runtime(self,plan=None):
        return TestRuntime(self.private,self.route,plan or self.plan,self.approval,lambda r:self.validator,
                           lambda *args: self.fail("No AI connection in this test"),clock=lambda:self.now)
    def signed(self,path,form):
        return urlencode(form).encode(),self.validator.compute_signature(self.route["public_origin"]+path,form)
    async def test_namespace_consent_and_expiry(self):
        runtime=self.runtime()
        paths={r.path for r in runtime.app.routes}
        self.assertIn(TEST.media,paths)
        self.assertNotIn(LIVE.media,paths)
        with self.assertRaises(ValueError):await runtime.flow.incoming(*self.signed(LIVE.incoming,self.form))
        with self.assertRaises(ValueError):await runtime.flow.incoming(*self.signed(TEST.incoming,{**self.form,"From":"+12025550103"}))
        xml=await runtime.flow.incoming(*self.signed(TEST.incoming,self.form))
        self.assertTrue(fromstring(xml).find("Gather").get("action").endswith(TEST.consent))
        yes={**self.form,"Digits":"1"}
        xml=await runtime.flow.consent(*self.signed(TEST.consent,yes))
        self.assertTrue(fromstring(xml).find("./Connect/Stream").get("url").endswith(TEST.media))
        self.assertFalse((self.private/"engage-live-ledger.sqlite3").exists())
        self.now+=181
        with self.assertRaises(PermissionError):await runtime.current()
        self.assertTrue(await runtime.flow.terminal(*self.signed(TEST.status,{**self.form,"CallStatus":"completed"})))
        self.now-=181
        with self.assertRaises(Denied):await self.runtime().flow.incoming(*self.signed(TEST.incoming,{**self.form,"CallSid":"CA"+"c"*32}))
    async def test_outgoing_exact_number_and_stop(self):
        rt=self.runtime({**self.plan,"direction":"outgoing"})
        calls=[]
        async def create(**kw):
            calls.append(kw)
            return self.sid
        self.assertTrue((await rt.outgoing("c"*32,create))["submitted"])
        self.assertEqual(calls[0]["to"],self.plan["number"])
        self.assertTrue(calls[0]["status_callback"].endswith(TEST.status))
        self.assertFalse(rt.stop()["carrier_termination_confirmed"])
        with self.assertRaises(PermissionError):await rt.outgoing("d"*32,create)
        self.assertEqual(len(calls),1)

    async def test_probe_admission_closed(self):
        rt=self.runtime()
        rt.admission_open=False
        with self.assertRaises(PermissionError):
            await rt.flow.incoming(*self.signed(TEST.incoming,self.form))
        self.assertFalse((rt.ledger.private/"attempt.reserved").exists())
        rt.admission_open=True
        await rt.flow.incoming(*self.signed(TEST.incoming,self.form))
        self.assertTrue((rt.ledger.private/"attempt.reserved").exists())
