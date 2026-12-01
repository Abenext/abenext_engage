import unittest
from urllib.parse import urlencode
from abenext_engage.inbound_policy import InboundGate,decode_form

CONFIG={"inbound_authorized":True,"account_sid":"AC"+"a"*32,"from_number":"+15550100123","to_number":"+15550100456","public_base":"https://example.invalid"}
FORM={"CallSid":"CA"+"b"*32,"AccountSid":CONFIG["account_sid"],"Direction":"inbound","From":CONFIG["to_number"],"To":CONFIG["from_number"]}
class Validator:
    def validate(self,url,form,signature):
        return url==CONFIG["public_base"]+"/engage-e1/incoming" and signature=="valid"
class InboundTests(unittest.TestCase):
    def test_form(self):
        self.assertEqual(decode_form(urlencode(FORM).encode()),FORM)
        for raw in (b"",b"From=a&From=b",b"bad",b"x"*16385):
            with self.assertRaises(ValueError):decode_form(raw)
    def test_claim_once(self):
        gate=InboundGate(CONFIG,Validator())
        self.assertEqual(gate.claim(FORM,"valid"),FORM["CallSid"])
        self.assertIsNone(gate.claim(FORM,"valid"))
    def test_wrong_identity(self):
        for key,value in (("From","+15550100999"),("To","+15550100999"),("Direction","outbound-api"),("AccountSid","AC"+"c"*32),("CallSid","bad")):
            gate=InboundGate(CONFIG,Validator())
            self.assertIsNone(gate.claim({**FORM,key:value},"valid"))
            self.assertFalse(gate.claimed)
    def test_disabled_and_bad_signature(self):
        self.assertIsNone(InboundGate({**CONFIG,"inbound_authorized":False},Validator()).claim(FORM,"valid"))
        self.assertIsNone(InboundGate(CONFIG,Validator()).claim(FORM,"wrong"))
