import unittest
from urllib.parse import urlencode
from abenext_engage.live_phone_policy import defaults
from abenext_engage.live_webhook_policy import signed_inbound

class Validator:
    def validate(self,url,form,signature):
        return url=="https://voice.example.invalid/engage-live/incoming" and signature=="valid"

class SignedInboundTests(unittest.TestCase):
    def setUp(self):
        self.cfg=defaults()
        self.cfg.update(incoming=True,incoming_mode="approved",allowed_numbers=["+12025550101"])
        self.form={"CallSid":"CA"+"a"*32,"AccountSid":"AC"+"b"*32,"Direction":"inbound","From":"+12025550101","To":"+12025550102"}
    def check(self,signature="valid",raw=None):
        return signed_inbound(raw or urlencode(self.form).encode(),signature,"https://voice.example.invalid","AC"+"b"*32,"+12025550102",self.cfg,Validator())
    def test_approved(self):
        self.assertEqual(self.check()["sid"],self.form["CallSid"])
    def test_bad_signature(self):
        with self.assertRaises(ValueError): self.check("invalid")
    def test_wrong_caller(self):
        self.form["From"]="+12025550103"
        with self.assertRaises(ValueError): self.check()
    def test_duplicate_field(self):
        with self.assertRaises(ValueError): self.check(raw=urlencode(self.form).encode()+b"&From=other")

    def test_open_incoming_signature_and_blocklist(self):
        self.cfg["incoming_mode"]="all"
        self.cfg["allowed_numbers"]=[]
        self.form["From"]="+12025550103"
        self.assertEqual(self.check()["number"],self.form["From"])
        with self.assertRaises(ValueError):self.check("invalid")
        self.cfg["blocked_numbers"]=[self.form["From"]]
        with self.assertRaises(ValueError):self.check()
