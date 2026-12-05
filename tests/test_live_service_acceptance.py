"""In-process ASGI acceptance checks of the existing production service.

Real Twilio SDK signatures over fictional forms. No provider connection,
production configuration mutation, grant issuance or caller consent evidence.
"""
import json
import tempfile
import unittest
from urllib.parse import urlencode
from xml.etree.ElementTree import fromstring

from twilio.request_validator import RequestValidator
from abenext_engage.live_call_flow import INCOMING,CONSENT,ARTIFACTS,STATUS
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_media_service import create_app,MEDIA
from abenext_engage.live_phone_policy import defaults

ORIGIN="https://voice.example.invalid"
SID="CA"+"a"*32
ACCOUNT="AC"+"b"*32
DIGEST="c"*64
TOKEN="fictional-ci-signature-key"
FORM={"CallSid":SID,"AccountSid":ACCOUNT,"Direction":"inbound",
      "From":"+12025550101","To":"+12025550102"}

class ServiceAcceptance(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        initialize(tmp.name)
        self.ledger=Ledger(tmp.name)
        self.validator=RequestValidator(TOKEN)
        self.route={"authorized":True,"digest":DIGEST,"public_origin":ORIGIN,
                    "account_sid":ACCOUNT,"calling_number":FORM["To"],"language":"English",
                    "settings":{**defaults(),"incoming":True,"recording":True,
                                "transcript":True,"automatic_summary":True}}
        self.stopped=False
        self.ai_connections=0
        async def load():return self.route
        def connect_ai(_):
            self.ai_connections+=1
            raise AssertionError("No AI connection in HTTP acceptance")
        self.app=create_app(self.ledger,load,lambda _:self.validator,connect_ai,
                            stop_check=lambda:self.stopped)
    async def post(self,path,values=None,*,signature=None,sign_path=None):
        form={**FORM,**(values or {})}
        sig=signature if signature is not None else self.validator.compute_signature(ORIGIN+(sign_path or path),form)
        payload=urlencode(form).encode("ascii")
        events=[]
        first=True
        async def receive():
            nonlocal first
            if not first:return {"type":"http.disconnect"}
            first=False
            return {"type":"http.request","body":payload,"more_body":False}
        async def send(message):events.append(message)
        await self.app({"type":"http","asgi":{"version":"3.0"},"http_version":"1.1",
            "method":"POST","scheme":"https","path":path,"raw_path":path.encode(),
            "root_path":"","query_string":b"","headers":[(b"host",b"voice.example.invalid"),
                (b"content-type",b"application/x-www-form-urlencoded"),
                (b"x-twilio-signature",sig.encode())],
            "client":("127.0.0.1",12345),"server":("voice.example.invalid",443)},receive,send)
        status=next(x["status"] for x in events if x["type"]=="http.response.start")
        body=b"".join(x.get("body",b"") for x in events if x["type"]=="http.response.body")
        return status,body
    def stage(self):
        with self.ledger.transaction() as db:
            row=db.execute("SELECT consent_stage FROM live_context WHERE request=?",("in:"+SID,)).fetchone()
            return None if row is None else row[0]
    def ticket_count(self):
        with self.ledger.transaction() as db:
            return db.execute("SELECT COUNT(*) FROM media_tickets").fetchone()[0]
    async def begin(self):
        status,body=await self.post(INCOMING)
        self.assertEqual(status,200)
        self.assertIn("automated AI assistant",body.decode())
        self.assertIsNotNone(fromstring(body).find("Gather"))
        self.assertEqual(self.stage(),0)
        self.assertEqual(self.ticket_count(),0)
    async def test_two_separate_consent_stages_and_one_use_media(self):
        await self.begin()
        status,body=await self.post(CONSENT,{"Digits":"1"})
        self.assertEqual(status,200)
        self.assertIn("audio recording",body.decode())
        self.assertIsNone(fromstring(body).find("Connect"))
        self.assertEqual(self.stage(),1)
        self.assertEqual(self.ticket_count(),0)
        status,body=await self.post(ARTIFACTS,{"Digits":"1"})
        self.assertEqual(status,200)
        ticket=fromstring(body).find("./Connect/Stream/Parameter").get("value")
        self.assertEqual(self.stage(),2)
        self.assertEqual(self.ticket_count(),1)
        self.assertEqual((await self.post(ARTIFACTS,{"Digits":"1"}))[0],403)
        self.assertEqual(self.ledger.claim_media(ticket,SID,DIGEST),"in:"+SID)
        with self.assertRaises(Denied):self.ledger.claim_media(ticket,SID,DIGEST)
        self.assertEqual(self.ai_connections,0)
    async def test_invalid_signature_wrong_path_and_early_artifact_consent(self):
        self.assertEqual((await self.post(INCOMING,signature="bad"))[0],403)
        self.assertIsNone(self.stage())
        await self.begin()
        self.assertEqual((await self.post(ARTIFACTS,{"Digits":"1"}))[0],403)
        self.assertEqual((await self.post(CONSENT,{"Digits":"1"},sign_path=ARTIFACTS))[0],403)
        self.assertEqual(self.stage(),0)
        self.assertEqual(self.ticket_count(),0)
    async def test_no_input_or_decline_no_ticket(self):
        await self.begin()
        for digits in ("","2"):
            status,body=await self.post(CONSENT,{"Digits":digits})
            self.assertEqual(status,200)
            self.assertIsNotNone(fromstring(body).find("Hangup"))
        self.assertEqual(self.stage(),-1)
        self.assertEqual(self.ticket_count(),0)
        self.assertEqual((await self.post(CONSENT,{"Digits":"1"}))[0],403)
        self.assertEqual((await self.post(ARTIFACTS,{"Digits":"1"}))[0],403)
        self.assertEqual(self.ticket_count(),0)
        self.assertEqual(self.ai_connections,0)
        self.assertEqual((await self.post(STATUS,{"CallStatus":"completed"}))[0],200)
    async def test_artifact_decline_blocks_late_acceptance(self):
        await self.begin()
        self.assertEqual((await self.post(CONSENT,{"Digits":"1"}))[0],200)
        status,body=await self.post(ARTIFACTS,{"Digits":"2"})
        self.assertEqual(status,200)
        self.assertIsNotNone(fromstring(body).find("Hangup"))
        self.assertEqual(self.stage(),-2)
        self.assertEqual((await self.post(ARTIFACTS,{"Digits":"1"}))[0],403)
        self.assertEqual(self.ticket_count(),0)
        self.assertEqual(self.ai_connections,0)
    async def test_disabled_and_stopped_service_deny_new_admission(self):
        self.route["authorized"]=False
        self.assertEqual((await self.post(INCOMING))[0],403)
        self.route["authorized"]=True
        self.stopped=True
        self.assertEqual((await self.post(INCOMING))[0],403)
        self.assertIsNone(self.stage())
        self.assertEqual(self.ticket_count(),0)
    async def test_urdu_prompt_requires_configured_consent_voice(self):
        self.route["language"]="Urdu"
        self.assertEqual((await self.post(INCOMING))[0],403)
        self.assertIsNone(self.stage())
        self.assertEqual(self.ticket_count(),0)

    async def test_call_end_request_blocks_artifact_consent(self):
        await self.begin()
        self.assertEqual((await self.post(CONSENT,{"Digits":"1"}))[0],200)
        self.ledger.request_end("in:"+SID)
        self.assertEqual((await self.post(ARTIFACTS,{"Digits":"1"}))[0],403)
        self.assertEqual(self.stage(),1)
        self.assertEqual(self.ticket_count(),0)
        self.assertEqual(self.ai_connections,0)
        self.assertEqual((await self.post(STATUS,{"CallStatus":"completed"}))[0],200)
