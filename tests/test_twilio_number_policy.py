import json
import unittest
from abenext_engage.twilio_number_policy import number_read

SID="AC"+"a"*32
NUMBER="+15550100123"
class Response:
    status=200
    def __init__(self,payload):self.payload=payload
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n):return json.dumps(self.payload).encode()
class Opener:
    def __init__(self,rows):self.rows=rows
    def open(self,request,timeout):
        assert request.get_method()=="GET"
        assert request.full_url.startswith("https://api.twilio.com/")
        return Response({"incoming_phone_numbers":self.rows})
class TwilioNumberTests(unittest.TestCase):
    def test_matching_voice(self):
        r=number_read(SID,"b"*32,NUMBER,Opener([{"account_sid":SID,"phone_number":NUMBER,"capabilities":{"voice":True}}]))
        self.assertTrue(r["verified"])
        self.assertNotIn(NUMBER,r["reason"])
    def test_wrong_account_or_no_voice(self):
        for row in ({"account_sid":"AC"+"c"*32,"phone_number":NUMBER,"capabilities":{"voice":True}},{"account_sid":SID,"phone_number":NUMBER,"capabilities":{"voice":False}}):
            self.assertFalse(number_read(SID,"b"*32,NUMBER,Opener([row]))["verified"])
