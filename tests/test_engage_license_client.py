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
    def test_central_hmac_contract(self):
        import json, hashlib, hmac
        from unittest.mock import patch
        from abenext_engage.engage_license_client import fetch_grant
        now=dt.datetime.now(dt.timezone.utc)
        key=Ed25519PrivateKey.generate()
        pub=base64.b64encode(key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)).decode()
        grant={"product":"abenext_engage","site":"example.invalid","route_digest":"a"*64,
               "not_before":(now-dt.timedelta(seconds=1)).isoformat(),"expires":(now+dt.timedelta(minutes=4)).isoformat(),
               "directions":["incoming"],"max_daily_calls":3,"max_seconds":60,"artifacts":False}
        reply={"message":{"ok":True,"result":{"grant":grant,"signature":base64.b64encode(key.sign(canonical(grant))).decode()}}}
        secret="dummysecret123"
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,n):return json.dumps(reply).encode()
        def open_request(req,timeout):
            body=json.loads(req.data)
            self.assertEqual(body["task"],"engage.grant")
            self.assertEqual(body["site_url"],"example.invalid")
            self.assertEqual(req.get_header("X-abenext-signature"),hmac.new(secret.encode(),req.data,hashlib.sha256).hexdigest())
            return Response()
        from unittest.mock import Mock
        opener=Mock();opener.open.side_effect=open_request
        with patch("abenext_engage.engage_license_client.urllib.request.build_opener",return_value=opener):
            self.assertEqual(fetch_grant("https://central.example.invalid",pub,{"key":"ABX-TEST123456","secret":secret},"example.invalid","a"*64,{**defaults(),"incoming":True}),grant)

    def test_origin(self):
        self.assertEqual(origin("https://central.example.invalid"),"https://central.example.invalid")
        for x in ("http://central.example.invalid","https://central.example.invalid/path","https://a:b@central.example.invalid","https://central.example.invalid?x=y"):
            with self.assertRaises(ValueError):origin(x)
