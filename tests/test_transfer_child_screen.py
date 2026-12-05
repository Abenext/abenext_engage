import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlencode
from xml.etree.ElementTree import fromstring
from twilio.request_validator import RequestValidator
from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_phone_policy import defaults as phone_defaults
from abenext_engage.transfer_draft_policy import defaults
from abenext_engage.transfer_carrier_plan import mapping_digest
from abenext_engage.transfer_history import append_observation
from abenext_engage.transfer_child_screen import claim_plan,signed_screen,accepted_child,SCREEN,CHOICE

class ScreeningTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        private=Path(tmp.name);initialize(private);self.ledger=Ledger(private)
        self.req="out:"+"a"*32;self.parent="CA"+"b"*32;self.digest="c"*64
        self.account="AC"+"d"*32;self.sid="CA"+"e"*32
        self.base="https://example.invalid"
        self.validator=RequestValidator("synthetic-token")
        options={**phone_defaults(),"outgoing":True}
        self.ledger.reserve(self.req,self.digest,"outgoing","+12025550101",options)
        self.ledger.bind(self.req,self.parent)
        self.ledger.archive_route({"authorized":True,"digest":self.digest,"account_sid":self.account,
            "auth_token":"synthetic-fixture","calling_number":"+12025550102","settings":options,"public_origin":self.base})
        self.ledger.advance_consent(self.req,self.parent,self.digest,1)
        ticket=self.ledger.issue_media(self.req,self.parent,self.digest)
        self.ledger.claim_media(ticket,self.parent,self.digest)
        append_observation(self.ledger,self.req,self.parent,self.digest,"human_requested","announcement_completed",1)
        append_observation(self.ledger,self.req,self.parent,self.digest,"human_requested","ringing",2,1)
        settings={**defaults(),"enabled":True,"ring_timeout":10,
            "destinations":[{"kind":"mobile","label":"Desk","destination":"+12025550103"}]}
        self.ctx={"transfer_authorized":True,"request":self.req,"parent_sid":self.parent,
            "digest":self.digest,"account_sid":self.account,"sequence":2,"settings":settings,
            "mapping":{},"mapping_digest":mapping_digest(settings,{}),"indices":(0,),
            "public_origin":self.base,"calling_number":"+12025550102","remaining_seconds":60,"leg_limit":1}
        self.child={"sid":self.sid,"parent_call_sid":self.parent,"account_sid":self.account,
            "direction":"outbound-dial","to":"+12025550103","status":"in-progress"}
        self.reads=0
    async def load(self):return self.ctx
    async def read(self,ctx,sid):
        self.reads+=1
        return self.child
    async def callback(self,path,digits=None,wrong=False):
        form={"AccountSid":self.account,"CallSid":self.sid}
        if digits is not None:form["Digits"]=digits
        sig=self.validator.compute_signature(self.base+(CHOICE if wrong else path),form)
        return await signed_screen(self.ledger,self.load,lambda ctx:self.validator,self.read,path,urlencode(form).encode(),sig)
    async def test_claim_screen_accept_replay(self):
        self.assertEqual(fromstring(claim_plan(self.ledger,self.ctx)).find("Dial/Number").text,"+12025550103")
        with self.assertRaises(Denied):claim_plan(Ledger(self.ledger.private),self.ctx)
        with self.assertRaises(Denied):await self.callback(CHOICE,"1")
        prompt=fromstring(await self.callback(SCREEN))
        self.assertTrue(prompt.find("Gather").get("action").endswith(CHOICE))
        self.assertIsNone(accepted_child(self.ledger,self.ctx))
        self.assertEqual(len(fromstring(await self.callback(CHOICE,"1"))),0)
        self.assertEqual(accepted_child(Ledger(self.ledger.private),self.ctx),self.sid)
        self.assertEqual(self.ledger.history()[0]["transfer_status"],"ringing")
        with self.assertRaises(Denied):await self.callback(CHOICE,"1")
    async def test_decline_no_late_acceptance(self):
        claim_plan(self.ledger,self.ctx)
        await self.callback(SCREEN)
        self.assertIsNotNone(fromstring(await self.callback(CHOICE,"")).find("Hangup"))
        with self.assertRaises(Denied):await self.callback(CHOICE,"1")
        self.assertIsNone(accepted_child(self.ledger,self.ctx))
    async def test_invalid_signature_child_and_stop(self):
        claim_plan(self.ledger,self.ctx)
        with self.assertRaises(Denied):await self.callback(SCREEN,wrong=True)
        self.assertEqual(self.reads,0)
        self.child["parent_call_sid"]="CA"+"f"*32
        with self.assertRaises(Denied):await self.callback(SCREEN)
        self.child["parent_call_sid"]=self.parent
        await self.callback(SCREEN)
        self.ledger.request_end(self.req)
        with self.assertRaises(Denied):await self.callback(CHOICE,"1")

    async def test_guarded_redirect_once_with_synthetic_transport(self):
        import json
        from urllib.parse import parse_qs
        from abenext_engage.live_carrier import Carrier
        ctx={**self.ctx,"bridge_ready":True,"handlers_ready":True}
        route={"authorized":True,"digest":self.digest,"account_sid":self.account,
            "auth_token":"b"*32,"calling_number":self.ctx["calling_number"],"public_origin":self.base,
            "settings":{**phone_defaults(),"outgoing":True}}
        parent={"sid":self.parent,"account_sid":self.account,"from":route["calling_number"],
            "to":"+12025550101","direction":"outbound-api","status":"in-progress"}
        requests=[]
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,n):return json.dumps(parent).encode()
        class Opener:
            def open(self,req,timeout):requests.append(req);return Response()
        async def current():return route.copy()
        async def original(digest):return route.copy()
        async def load():return ctx.copy()
        carrier=Carrier(self.ledger,current,original,opener=Opener())
        self.assertEqual(await carrier.redirect_transfer(load),{"submitted":True,"bridge_confirmed":False})
        with self.assertRaises(Denied):await carrier.redirect_transfer(load)
        posts=[r for r in requests if r.data]
        self.assertEqual(len(posts),1)
        self.assertIn("<Dial",parse_qs(posts[0].data.decode())["Twiml"][0])
        self.assertEqual(self.ledger.history()[0]["transfer_status"],"ringing")

    async def test_opt_in_signed_child_and_result_endpoints(self):
        from abenext_engage.transfer_result_service import TransferCallbacks,CHILD,RESULT
        from abenext_engage.live_media_service import create_app
        claim_plan(self.ledger,self.ctx)
        service=TransferCallbacks(self.ledger,self.load,lambda ctx:self.validator,self.read)
        app=create_app(self.ledger,self.load,lambda ctx:self.validator,None,
            stop_check=lambda:False,transfer_callbacks=service)
        default=create_app(self.ledger,self.load,lambda ctx:self.validator,None,stop_check=lambda:False)
        self.assertNotIn(RESULT,[r.path for r in default.routes])
        async def post(path,fields,valid=True):
            sig=self.validator.compute_signature(self.base+path,fields) if valid else "invalid"
            events=[]
            async def receive():
                return {"type":"http.request","body":urlencode(fields).encode(),"more_body":False}
            async def send(message):events.append(message)
            await app({"type":"http","asgi":{"version":"3.0"},"http_version":"1.1",
                "method":"POST","scheme":"https","path":path,"raw_path":path.encode(),
                "root_path":"","query_string":b"","headers":[(b"host",b"example.invalid"),
                    (b"content-type",b"application/x-www-form-urlencoded"),(b"x-twilio-signature",sig.encode())],
                "client":("127.0.0.1",12345),"server":("example.invalid",443)},receive,send)
            return (next(x["status"] for x in events if x["type"]=="http.response.start"),
                b"".join(x.get("body",b"") for x in events if x["type"]=="http.response.body"))
        child={"CallSid":self.sid,"AccountSid":self.account,"ParentCallSid":self.parent}
        self.assertEqual((await post(CHILD,child,False))[0],403)
        self.assertEqual((await post(CHILD,child))[0],200)
        self.assertEqual((await post(SCREEN,child))[0],200)
        self.assertEqual((await post(CHOICE,{**child,"Digits":"1"}))[0],200)
        self.child["status"]="completed"
        action={"CallSid":self.parent,"AccountSid":self.account,"DialCallSid":self.sid,
            "DialBridged":"true","DialCallStatus":"completed"}
        status,body=await post(RESULT,action)
        self.assertEqual(status,200)
        self.assertIsNotNone(fromstring(body).find("Hangup"))
        self.assertEqual(self.ledger.history()[0]["transfer_status"],"human_confirmed")
        self.assertEqual((await post(RESULT,action))[0],403)

    async def test_answered_without_acceptance_remains_uncertain(self):
        from abenext_engage.transfer_result_service import TransferCallbacks,RESULT
        claim_plan(self.ledger,self.ctx)
        self.child["status"]="completed"
        service=TransferCallbacks(self.ledger,self.load,lambda ctx:self.validator,self.read)
        form={"CallSid":self.parent,"AccountSid":self.account,"DialCallSid":self.sid,
            "DialBridged":"true","DialCallStatus":"completed"}
        await service.handle(RESULT,urlencode(form).encode(),self.validator.compute_signature(self.base+RESULT,form))
        self.assertEqual(self.ledger.history()[0]["transfer_status"],"uncertain")
