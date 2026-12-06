"""Offline real SDK signature, synthetic carrier, durable call lifecycle; no provider I/O."""
import asyncio
import tempfile
import unittest
import time
import io
import wave
from urllib.parse import urlencode
from xml.etree.ElementTree import fromstring
from twilio.request_validator import RequestValidator
from abenext_engage.live_call_flow import CallFlow,INCOMING,CONSENT,ARTIFACTS,STATUS
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_phone_policy import defaults
from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_artifact_worker import wav,summary_tick

class SignedCallFlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        initialize(tmp.name)
        self.ledger=Ledger(tmp.name)
        self.validator=RequestValidator("fictional-test-token")
        settings=defaults();settings.update(incoming=True,outgoing=True,daily_calls=3,recording=True,transcript=True,automatic_summary=True)
        self.route={"authorized":True,"settings":settings,"public_origin":"https://voice.example.invalid",
            "account_sid":"AC"+"a"*32,"calling_number":"+12025550101","digest":"b"*64,"language":"English"}
        self.flow=CallFlow(self.ledger,self.load,lambda route:self.validator)
        self.sid="CA"+"c"*32
        self.form={"CallSid":self.sid,"AccountSid":self.route["account_sid"],"Direction":"inbound",
            "From":"+12025550102","To":self.route["calling_number"]}
        self.submissions=[]
    async def load(self):
        return self.route
    def signed(self,path,form):
        return urlencode(form).encode(),self.validator.compute_signature(self.route["public_origin"]+path,form)
    async def fake_call(self,**kw):
        self.submissions.append(kw)
        return self.sid
    async def test_incoming_artifacts_and_terminal(self):
        raw,sig=self.signed(INCOMING,self.form)
        with self.assertRaises(ValueError):await self.flow.incoming(raw,"wrong")
        self.assertIsNotNone(fromstring(await self.flow.incoming(raw,sig)).find("Gather"))
        self.assertIsNotNone(fromstring(await self.flow.incoming(raw,sig)).find("Hangup"))
        req="in:"+self.sid
        with self.assertRaises(Denied):self.ledger.issue_media(req,self.sid,self.route["digest"])
        yes={**self.form,"Digits":"1"}
        with self.assertRaises(Denied):await self.flow.consent(*self.signed(ARTIFACTS,yes),artifacts=True)
        self.assertTrue(fromstring(await self.flow.consent(*self.signed(CONSENT,yes))).find("Gather").get("action").endswith(ARTIFACTS))
        with self.assertRaises(Denied):self.ledger.issue_media(req,self.sid,self.route["digest"],required_stage=2)
        xml=await self.flow.consent(*self.signed(ARTIFACTS,yes),artifacts=True)
        token=fromstring(xml).find("./Connect/Stream/Parameter").get("value")
        self.assertEqual(self.ledger.claim_media(token,self.sid,self.route["digest"]),req)
        with self.assertRaises(Denied):self.ledger.claim_media(token,self.sid,self.route["digest"])
        audio=wav(bytes([255])*80)
        with wave.open(io.BytesIO(audio)) as r:
            self.assertEqual((r.getframerate(),r.getnframes()),(8000,80))
        self.ledger.close_media(req,time.time()+60,[{"role":"tester","text":"Fictional question"}],audio,None,True,{})
        self.assertEqual(self.ledger.artifact(req,"received_audio"),audio)
        self.assertTrue(await self.flow.terminal(*self.signed(STATUS,{**self.form,"CallStatus":"completed"})))
        async def fake_summary(route,lines):
            self.assertIn("Fictional question",lines)
            return "Fictional summary draft"
        self.assertTrue(await summary_tick(self.ledger,self.load,fake_summary))
        self.assertFalse(await summary_tick(self.ledger,self.load,fake_summary))
        self.assertEqual(self.ledger.artifact(req,"summary"),"Fictional summary draft")
    async def test_outgoing_confirmation_and_duplicate(self):
        number="+12025550103"
        request="d"*32
        with self.assertRaises(ValueError):await self.flow.outgoing(request,number,"wrong",self.fake_call)
        self.assertEqual(self.submissions,[])
        confirm="AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES"
        self.assertTrue((await self.flow.outgoing(request,number,confirm,self.fake_call))["submitted"])
        self.assertEqual(len(self.submissions),1)
        self.assertFalse(self.submissions[0]["record"])
        self.assertTrue((await self.flow.outgoing(request,number,confirm,self.fake_call))["duplicate"])
        self.assertEqual(len(self.submissions),1)
        form={**self.form,"Direction":"outbound-api","From":self.route["calling_number"],"To":number,"CallStatus":"completed"}
        self.assertTrue(await self.flow.terminal(*self.signed(STATUS,form)))
    async def test_denied_route_and_blocklist(self):
        self.route["settings"]["blocked_numbers"]=[self.form["From"]]
        with self.assertRaises(ValueError):await self.flow.incoming(*self.signed(INCOMING,self.form))
        self.route["authorized"]=False
        with self.assertRaises(ValueError):await self.flow.outgoing("e"*32,"+12025550103","AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES",self.fake_call)
        self.assertEqual(self.submissions,[])


    async def test_opt_in_urdu_speech_requires_exact_stage_and_confidence(self):
        self.route.update(language="Urdu",consent_tts_voice="approved-test-voice",
            consent_speech_approved=True,consent_speech_model="googlev2_chirp_3")
        prompt=fromstring(await self.flow.incoming(*self.signed(INCOMING,self.form)))
        self.assertEqual(prompt[0].tag,"Say")
        self.assertEqual(prompt.find("Gather").get("language"),"ur-PK")
        form={**self.form,"SpeechResult":"میں اے آئی سے بات کرنے کی اجازت دیتا ہوں","Confidence":"0.95"}
        next_prompt=fromstring(await self.flow.consent(*self.signed(CONSENT,form)))
        self.assertEqual(next_prompt.find("Gather").get("action"),self.route["public_origin"]+ARTIFACTS)
        form={**self.form,"SpeechResult":"میں ریکارڈ محفوظ کرنے کی اجازت دیتا ہوں","Confidence":"0.95"}
        xml=fromstring(await self.flow.consent(*self.signed(ARTIFACTS,form),artifacts=True))
        self.assertIsNotNone(xml.find("Connect"))

    def test_urdu_speech_choice_fail_closed(self):
        from abenext_engage.live_call_flow import consent_choice
        route={**self.route,"language":"Urdu","consent_speech_approved":True,
            "consent_speech_model":"googlev2_chirp_3"}
        yes={"SpeechResult":"میں اے آئی سے بات کرنے کی اجازت دیتا ہوں","Confidence":"0.95"}
        self.assertTrue(consent_choice(route,yes))
        self.assertFalse(consent_choice(route,yes,True))
        self.assertFalse(consent_choice(route,{"SpeechResult":yes["SpeechResult"]}))
        for conf in ("0.89","nan","inf","2"):
            self.assertFalse(consent_choice(route,{**yes,"Confidence":conf}))
        self.assertFalse(consent_choice(route,{**yes,"SpeechResult":"نہیں"}))
        self.assertFalse(consent_choice(route,{**yes,"Digits":"1"}))
        self.assertTrue(consent_choice(route,{"Digits":"1"}))
        self.assertFalse(consent_choice({**route,"consent_speech_approved":False},yes))
