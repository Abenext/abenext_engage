import json
import unittest
from abenext_engage.channel_verify import verify,request_for

class Response:
    status=200
    def __init__(self,data):self.data=data
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n):return self.data if isinstance(self.data,bytes) else json.dumps(self.data).encode()
class Opener:
    def __init__(self,data):self.data=data;self.requests=[]
    def open(self,request,timeout):self.requests.append(request);return Response(self.data)
class VerifyChannelTests(unittest.TestCase):
    def test_meta_identity(self):
        for channel,field,path in (("whatsapp","verified_name","123"),("messenger","name","me"),("instagram","username","123")):
            profile={"channel":channel,"account":"123","token":"dummy-access"}
            o=Opener({"id":"123",field:"Fictional"})
            self.assertTrue(verify(profile,o)["verified"])
            self.assertEqual(o.requests[0].get_method(),"GET")
            self.assertTrue(o.requests[0].full_url.startswith("https://graph.facebook.com/v25.0/"+path+"?fields="))
            self.assertNotIn(profile["token"],o.requests[0].full_url)
            self.assertFalse(verify(profile,Opener({"id":"456",field:"Fictional"}))["verified"])
            self.assertFalse(verify(profile,Opener({"id":"123"}))["verified"])
    def test_telegram(self):
        p={"channel":"telegram","account":"123","token":"123:"+"x"*25}
        o=Opener({"ok":True,"result":{"id":123,"is_bot":True}})
        self.assertTrue(verify(p,o)["verified"])
        self.assertTrue(o.requests[0].full_url.endswith("/getMe"))
        self.assertFalse(verify(p,Opener({"ok":True,"result":{"id":123,"is_bot":False}}))["verified"])
        self.assertFalse(verify({**p,"account":"456"},o)["verified"])
    def test_fail_closed(self):
        p={"channel":"whatsapp","account":"123","token":"dummy-access"}
        self.assertFalse(verify(p,Opener(b"x"*65537))["verified"])
        self.assertFalse(verify(p,Opener({"error":{"message":"private-token"}}))["verified"])
        with self.assertRaises(ValueError):request_for({**p,"account":"../evil"})
        o=Opener({})
        self.assertTrue(verify({"channel":"website"},o)["local_ready"])
        self.assertEqual(o.requests,[])
