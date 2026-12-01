import json
import unittest
from abenext_engage.voice_connection_verify import verify_read
APP="12345678-1234-1234-1234-123456789abc"
class Response:
    status=200
    def __init__(self,data):self.data=data
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n):return self.data
class Opener:
    def __init__(self,data):self.data=data;self.requests=[]
    def open(self,request,timeout):
        self.requests.append(request)
        return Response(self.data if isinstance(self.data,bytes) else json.dumps(self.data).encode())
class ExtendedVerification(unittest.TestCase):
    def test_reads(self):
        for provider,endpoint,account,extra,data in (
            ("Vonage","","12345678",APP,{"id":APP,"capabilities":{"voice":{}}}),
            ("Bandwidth","","12345",APP,("<ApplicationProvisioningResponse><Application><ApplicationId>"+APP+"</ApplicationId><ServiceType>Voice-V2</ServiceType></Application></ApplicationProvisioningResponse>").encode()),
            ("SignalWire","https://test.signalwire.com",APP,"",{"sid":APP,"status":"active"}),
            ("DIDWW","","","",{"data":{"type":"balances","attributes":{}}})):
            o=Opener(data)
            result=verify_read({"provider":provider,"method":"Voice API","endpoint":endpoint},{"auth":"credential","account":account,"secret":"dummy-secret","extra":extra},o)
            self.assertTrue(result["verified"],provider)
            self.assertEqual(o.requests[0].get_method(),"GET")
    def test_reject_signalwire_lookalike(self):
        o=Opener({})
        self.assertFalse(verify_read({"provider":"SignalWire","method":"Voice API","endpoint":"https://test.signalwire.com.evil.invalid"},{"auth":"credential","account":APP,"secret":"dummy-secret"},o)["verified"])
        self.assertEqual(o.requests,[])
