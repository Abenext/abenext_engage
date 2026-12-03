import json
import unittest
from urllib.parse import parse_qs
from abenext_engage.telephone_test_carrier import Carrier

class Response:
    status=201
    def __init__(self,data):self.data=data
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def read(self,n):return json.dumps(self.data).encode()
class Opener:
    def __init__(self,row):self.row=row;self.requests=[]
    def open(self,req,timeout):
        self.requests.append(req)
        return Response(self.row)
class CarrierTests(unittest.IsolatedAsyncioTestCase):
    async def test_fixed_origin_and_no_retry(self):
        c={"sid":"AC"+"a"*32,"token":"b"*32,"calling_number":"+12025550101"}
        row={"sid":"CA"+"c"*32,"account_sid":c["sid"],"from":c["calling_number"],"to":"+12025550102","direction":"outbound-api","status":"queued"}
        opener=Opener(row)
        adapter=Carrier(c,row["to"],"https://voice.example.invalid",30,opener=opener)
        options={"to":row["to"],"from_":row["from"],"timeout":20,"time_limit":30,"record":False,"status_callback":"https://voice.example.invalid/engage-test/status","status_callback_method":"POST","status_callback_event":["completed"],"twiml":'<Response><Gather action="https://voice.example.invalid/engage-test/consent"><Say>Test</Say></Gather><Hangup /></Response>'}
        with self.assertRaises(PermissionError):await adapter.create(**{**options,"to":"+12025550103"})
        self.assertEqual(await adapter.create(**options),row["sid"])
        req=opener.requests[0]
        self.assertTrue(req.full_url.startswith("https://api.twilio.com/2010-04-01/Accounts/"))
        self.assertEqual(parse_qs(req.data.decode())["TimeLimit"],["30"])
        with self.assertRaises(PermissionError):await adapter.create(**options)
        self.assertEqual(len(opener.requests),1)
        opener.row={**row,"to":"+12025550103"}
        with self.assertRaises(ValueError):await adapter.fetch(row["sid"])
