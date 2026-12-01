import json
import unittest
from abenext_engage.voice_connection_verify import verify_read,request_for,supported

class Response:
    status=200
    def __init__(self,data):self.data=data
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n):return json.dumps(self.data).encode()
class Opener:
    def __init__(self,data):self.data=data;self.requests=[]
    def open(self,request,timeout):
        self.requests.append(request)
        return Response(self.data)
class VoiceVerifyTests(unittest.TestCase):
    def test_telnyx(self):
        c={"provider":"Telnyx","method":"Voice API","endpoint":""}
        p={"auth":"credential","account":"123456789","secret":"dummy-secret"}
        o=Opener({"data":{"id":p["account"],"active":True}})
        self.assertTrue(verify_read(c,p,o)["verified"])
        self.assertEqual(o.requests[0].get_method(),"GET")
        self.assertEqual(o.requests[0].full_url,"https://api.telnyx.com/v2/call_control_applications/123456789")
        self.assertFalse(verify_read(c,p,Opener({"data":{"id":p["account"],"active":False}}))["verified"])
    def test_plivo(self):
        c={"provider":"Plivo","method":"Voice API","endpoint":"https://api.plivo.com"}
        p={"auth":"credential","account":"MA123456789","secret":"dummy-secret"}
        self.assertTrue(verify_read(c,p,Opener({"auth_id":p["account"]}))["verified"])
        self.assertFalse(verify_read(c,p,Opener({"auth_id":"wrong"}))["verified"])
    def test_no_arbitrary_targets(self):
        p={"auth":"credential","account":"123456789","secret":"dummy-secret"}
        for endpoint in ("https://evil.invalid","https://api.telnyx.com.evil.invalid","http://127.0.0.1:8080"):
            o=Opener({})
            self.assertFalse(verify_read({"provider":"Telnyx","method":"Voice API","endpoint":endpoint},p,o)["verified"])
            self.assertEqual(o.requests,[])
        self.assertFalse(supported({"provider":"Zong","method":"SIP Trunk"}))
        with self.assertRaises(ValueError):
            request_for({"provider":"Telnyx","method":"Voice API"},{**p,"account":"../secret"})
