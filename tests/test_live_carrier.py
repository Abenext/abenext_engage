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

    async def test_durable_claim_prevents_second_write_before_bind(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger=Ledger(Path(tmp));settings={**defaults(),"outgoing":True}
            request="out:"+"a"*32;digest="b"*64;number="+12025550102"
            ledger.reserve(request,digest,"outgoing",number,settings)
            self.assertTrue(ledger.claim_dispatch(request,digest,number))
            with self.assertRaises(Denied):ledger.claim_dispatch(request,digest,number)
            with self.assertRaises(Denied):ledger.bound_attempt(request)
