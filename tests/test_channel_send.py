import json
import unittest
from abenext_engage.channel_send import eligible,recipient_for,request_for,send_once,attempt_key,TEXT
class Response:
    status=200
    def __init__(self,data):self.data=data
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n):return json.dumps(self.data).encode()
class Opener:
    def __init__(self,data):self.data=data;self.requests=[]
    def open(self,request,timeout):self.requests.append(request);return Response(self.data)
class SendTests(unittest.TestCase):
    def test_allowlist(self):
        allow={"telegram":{"account":"123","recipient":"456"},"whatsapp":{"account":"123","recipient":"15550100123"}}
        self.assertEqual(eligible(1,allow),["whatsapp","telegram"])
        self.assertEqual(eligible(True,allow),[])
        with self.assertRaises(ValueError):recipient_for("telegram",allow,"999")
        self.assertEqual(eligible(1,{"telegram":{"account":"123","recipient":"-456"}}),[])
        self.assertEqual(attempt_key("telegram","123","456"),attempt_key("telegram","123","456"))
    def test_telegram(self):
        p={"channel":"telegram","account":"123","token":"123:"+"x"*25}
        o=Opener({"ok":True,"result":{"chat":{"id":456,"type":"private"},"message_id":1,"text":TEXT}})
        self.assertTrue(send_once(p,"456",o)["accepted"])
        self.assertEqual(len(o.requests),1)
        self.assertEqual(o.requests[0].get_method(),"POST")
        self.assertEqual(json.loads(o.requests[0].data)["text"],TEXT)
        self.assertFalse(send_once(p,"457",o)["accepted"])
        with self.assertRaises(ValueError):request_for(p,"@group")
    def test_whatsapp(self):
        p={"channel":"whatsapp","account":"123","token":"dummy-access"}
        to="15550100123"
        o=Opener({"messaging_product":"whatsapp","contacts":[{"wa_id":to}],"messages":[{"id":"wamid.test"}]})
        self.assertTrue(send_once(p,to,o)["accepted"])
        self.assertEqual(json.loads(o.requests[0].data)["to"],to)
        self.assertFalse(send_once(p,to,Opener({"messages":[{"id":"test"}]}))["accepted"])
        self.assertNotIn(p["token"],o.requests[0].full_url)
        with self.assertRaises(ValueError):request_for({**p,"channel":"instagram"},to)
        with self.assertRaises(ValueError):request_for(p,to,page_id="777")
