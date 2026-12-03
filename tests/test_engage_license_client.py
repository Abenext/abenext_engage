import base64
import datetime as dt
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from abenext_engage.engage_license_client import origin,accept_response
from abenext_engage.live_authorization_policy import canonical
from abenext_engage.live_phone_policy import defaults

class CentralClientTests(unittest.TestCase):
    def test_signed_grant(self):
        now=dt.datetime(2026,12,3,tzinfo=dt.timezone.utc)
        key=Ed25519PrivateKey.generate()
        pub=base64.b64encode(key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)).decode()
        s=defaults();s.update(incoming=True)
        grant={"product":"abenext_engage","site":"example.invalid","route_digest":"a"*64,"not_before":now.isoformat(),
            "expires":(now+dt.timedelta(minutes=5)).isoformat(),"directions":["incoming"],"max_daily_calls":3,"max_seconds":60,"artifacts":False}
        sig=base64.b64encode(key.sign(canonical(grant))).decode()
        data={"message":{"ok":True,"grant":grant,"signature":sig}}
        self.assertEqual(accept_response(data,pub,"example.invalid","a"*64,s,now=now),grant)
        with self.assertRaises(ValueError):accept_response(data,pub,"example.invalid","b"*64,s,now=now)
        with self.assertRaises(ValueError):accept_response(data,pub,"example.invalid","a"*64,{**s,"outgoing":True},now=now)
        with self.assertRaises(Exception):accept_response(data,pub,"example.invalid","a"*64,s,now=now+dt.timedelta(minutes=5))
    def test_origin(self):
        self.assertEqual(origin("https://central.example.invalid"),"https://central.example.invalid")
        for x in ("http://central.example.invalid","https://central.example.invalid/path","https://a:b@central.example.invalid","https://central.example.invalid?x=y"):
            with self.assertRaises(ValueError):origin(x)
