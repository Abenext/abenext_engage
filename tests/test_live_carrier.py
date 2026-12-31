import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs
from abenext_engage.live_carrier import Carrier
from abenext_engage.live_call_flow import CallFlow
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_phone_policy import defaults

class Response:
    status=200
    def __init__(self,row):self.row=row
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def read(self,n):return json.dumps(self.row).encode()

class Opener:
    def __init__(self,row):self.row=row;self.requests=[]
    def open(self,request,timeout):
        self.requests.append(request)
        if request.data and parse_qs(request.data.decode()).get("Status")==["completed"]:
            self.row={**self.row,"status":"completed"}
        return Response(self.row)

class CarrierTests(unittest.IsolatedAsyncioTestCase):
    async def test_dispatch_and_reconcile(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger=Ledger(Path(tmp))
            route={"authorized":True,"digest":"d"*64,"account_sid":"AC"+"a"*32,"auth_token":"b"*32,
                   "calling_number":"+12025550101","public_origin":"https://voice.example.invalid","language":"English",
                   "settings":{**defaults(),"outgoing":True}}
            peer="+12025550102";sid="CA"+"c"*32
            opener=Opener({"sid":sid,"account_sid":route["account_sid"],"from":route["calling_number"],"to":peer,"direction":"outbound-api","status":"in-progress"})
            async def current():return route.copy()
            async def original(digest):return route.copy()
            carrier=Carrier(ledger,current,original,opener=opener)
            flow=CallFlow(ledger,current,None)
            request="f"*32
            result=await flow.outgoing(request,peer,"AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES",carrier=carrier)
            self.assertTrue(result["submitted"])
            self.assertEqual(len(opener.requests),1)
            post=opener.requests[0]
            self.assertTrue(post.full_url.startswith("https://api.twilio.com/2010-04-01/Accounts/"))
            params=parse_qs(post.data.decode())
            self.assertEqual(params["Record"],["false"])
            self.assertEqual(params["TimeLimit"],["60"])
            self.assertIn("engage-live/consent",params["Twiml"][0])
            duplicate=await flow.outgoing(request,peer,"AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES",carrier=carrier)
            self.assertTrue(duplicate["duplicate"])
            with self.assertRaises(Denied):ledger.claim_dispatch("out:"+request,route["digest"],peer)
            self.assertEqual(len(opener.requests),1)
            with self.assertRaises(Denied):await carrier.reconcile("out:"+"e"*32,hangup=True)
            opener.row={**opener.row,"to":"+12025550103"}
            with self.assertRaises(Denied):await carrier.reconcile("out:"+request,hangup=True)
            opener.row={**opener.row,"to":peer}
            done=await carrier.reconcile("out:"+request,hangup=True)
            self.assertTrue(done["carrier_termination_confirmed"])
            self.assertEqual(ledger.history()[0]["terminal"],"completed")

    def outgoing(self,tmp,row,**extra):
        from abenext_engage.call_opening import validate
        from abenext_engage.live_artifact_crypto import initialize
        initialize(Path(tmp));ledger=Ledger(Path(tmp))
        route={"authorized":True,"digest":"d"*64,"account_sid":"AC"+"a"*32,"auth_token":"b"*32,"calling_number":"+12025550101",
               "public_origin":"https://voice.example.invalid","language":"Urdu","voice":"Charon","consent_tts_voice":"Google.hi-IN-Chirp3-HD-Charon",
               "company_name":"Example","settings":{**defaults(),"incoming":True,"outgoing":True},
               "opening":validate({"menu":[{"digit":"1","label":"Sales"},{"digit":"2","label":"Support"}]}),**extra}
        async def current():return route.copy()
        async def original(digest):return route.copy()
        opener=Opener(row)
        carrier=Carrier(ledger,current,original,opener=opener)
        return ledger,opener,carrier,CallFlow(ledger,current,None),route

    async def call(self,flow,carrier,request="f"*32):
        return await flow.outgoing(request,"+12025550102","AUTHORIZE_APPROVED_OUTGOING_CALL_AND_CHARGES",carrier=carrier)

    async def test_outgoing_call_with_a_menu_is_sent(self):
        with tempfile.TemporaryDirectory() as tmp:
            row={"sid":"CA"+"c"*32,"account_sid":"AC"+"a"*32,"from":"+12025550101","to":"+12025550102","direction":"outbound-api","status":"queued"}
            _,opener,carrier,flow,_=self.outgoing(tmp,row)
            self.assertTrue((await self.call(flow,carrier))["submitted"])
            self.assertNotIn("Support",parse_qs(opener.requests[0].data.decode())["Twiml"][0])

    async def test_refused_or_unsent_calls_free_the_line(self):
        import io,urllib.error
        with tempfile.TemporaryDirectory() as tmp:
            ledger,opener,carrier,flow,route=self.outgoing(tmp,{})
            def refuse(request,timeout):raise urllib.error.HTTPError("https://x",400,"no",{},io.BytesIO(b'{"code":21219}'))
            opener.open=refuse
            result=await self.call(flow,carrier)
            self.assertFalse(result["uncertain"]);self.assertIn("trial",result["reason"])
            self.assertEqual(ledger.active_calls(),[])
            route["settings"]={**route["settings"],"blocked_numbers":[]}
            async def slow():raise TimeoutError
            carrier.load=slow
            result=await self.call(flow,carrier,"a"*32)
            self.assertFalse(result["uncertain"]);self.assertIn("nothing was charged",result["reason"])
            self.assertEqual(ledger.active_calls(),[])

    async def test_lost_answer_is_looked_up_and_never_dialled_again(self):
        import time
        from email.utils import format_datetime
        import datetime as dt
        for listed,state in ((True,"uncertain"),(False,"terminal")):
            with self.subTest(listed=listed),tempfile.TemporaryDirectory() as tmp:
                ledger,opener,carrier,flow,_=self.outgoing(tmp,{})
                def broken(request,timeout):raise OSError
                good,opener.open=opener.open,broken
                self.assertTrue((await self.call(flow,carrier))["uncertain"])
                request="out:"+"f"*32;created=time.time()
                self.assertEqual(await carrier.recover(request,created,now=created+30),"waiting")
                call={"sid":"CA"+"c"*32,"account_sid":"AC"+"a"*32,"to":"+12025550102","direction":"outbound-api",
                      "date_created":format_datetime(dt.datetime.fromtimestamp(created,dt.timezone.utc))}
                opener.open=good;opener.row={"calls":[{**call,"to":"+12025550109"}]+([call] if listed else [])}
                self.assertEqual(await carrier.recover(request,created,now=created+200),"found" if listed else "released")
                self.assertTrue(all(r.data is None for r in opener.requests))
                rows=ledger.history();self.assertEqual(rows[0]["state"],state)
                self.assertEqual(bool(ledger.active_calls()),listed)

    async def test_call_blocked_before_this_version_is_released(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger=Ledger(Path(tmp));request="out:"+"a"*32
            ledger.reserve(request,"b"*64,"outgoing","+12025550102",{**defaults(),"outgoing":True})
            ledger.uncertain(request)
            self.assertTrue(ledger.release_unsent(request))
            self.assertEqual(ledger.active_calls(),[])

    async def test_durable_claim_prevents_second_write_before_bind(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger=Ledger(Path(tmp));settings={**defaults(),"outgoing":True}
            request="out:"+"a"*32;digest="b"*64;number="+12025550102"
            ledger.reserve(request,digest,"outgoing",number,settings)
            self.assertTrue(ledger.claim_dispatch(request,digest,number))
            with self.assertRaises(Denied):ledger.claim_dispatch(request,digest,number)
            with self.assertRaises(Denied):ledger.bound_attempt(request)
