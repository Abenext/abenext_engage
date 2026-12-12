import hashlib
import hmac
import json
import tempfile
import unittest
from abenext_engage.channel_intake import decode,fictional_event,exchange_identity,exchange_lock

class IntakeTests(unittest.TestCase):
    def signed(self,channel,data,account="123"):
        raw=json.dumps(data).encode()
        signature="sha256="+hmac.new(b"dummy-secret",raw,hashlib.sha256).hexdigest()
        return decode(channel,raw,signature,"dummy-secret",account)
    def test_whatsapp(self):
        value={"object":"whatsapp_business_account","entry":[{"changes":[{"field":"messages","value":{"metadata":{"phone_number_id":"123"},"messages":[{"from":"456","id":"wamid.test","type":"text","text":{"body":"Hello"}}]}}]}]}
        self.assertEqual(self.signed("whatsapp",value),[{"peer":"456","event_id":"wamid.test","text":"Hello"}])
        self.assertEqual(self.signed("whatsapp",value,"999"),[])
    def test_meta_signature_and_echo(self):
        for c,obj in (("messenger","page"),("instagram","instagram")):
            msg={"sender":{"id":"456"},"recipient":{"id":"123"},"message":{"mid":"m_test","text":"Hello"}}
            data={"object":obj,"entry":[{"id":"123","messaging":[msg]}]}
            self.assertEqual(len(self.signed(c,data)),1)
            msg["message"]["is_echo"]=True
            self.assertEqual(self.signed(c,data),[])
            with self.assertRaises(ValueError):decode(c,json.dumps(data).encode(),"sha256=wrong","dummy-secret","123")
    def test_telegram(self):
        data={"update_id":42,"message":{"chat":{"id":456,"type":"private"},"from":{"id":456,"is_bot":False},"text":"Hello"}}
        raw=json.dumps(data).encode()
        self.assertEqual(decode("telegram",raw,"dummy","dummy","123")[0]["event_id"],"42")
        with self.assertRaises(ValueError):decode("telegram",raw,"bad","dummy","123")
    def test_namespaces_and_replay(self):
        event=fictional_event("TEST-A","TEST-1","Hello")
        key=b"x"*32
        first=exchange_identity(key,"website","website",event,"a"*64)
        self.assertEqual(first,exchange_identity(key,"website","website",event,"a"*64))
        changed=exchange_identity(key,"website","website",event,"b"*64)
        self.assertNotEqual(first[0],changed[0])
        self.assertEqual(first[1],changed[1])
        other=exchange_identity(key,"telegram","123",event,"a"*64)
        self.assertNotEqual(first,other)
        self.assertNotEqual(first[0],exchange_identity(key,"website","website",fictional_event("TEST-B","TEST-2","Hello"),"a"*64)[0])
        with tempfile.TemporaryDirectory() as directory:
            with exchange_lock(directory,first[0]):
                with self.assertRaises(BlockingIOError):
                    with exchange_lock(directory,first[0]):pass
        self.assertEqual(fictional_event("real-peer","TEST-1","Hello")["peer"],"real-peer")
        with self.assertRaises(ValueError):fictional_event("<unsafe>","TEST-1","Hello")
