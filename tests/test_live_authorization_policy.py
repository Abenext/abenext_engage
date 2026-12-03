import datetime as dt
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from abenext_engage.live_authorization_policy import canonical,verify_grant,check_settings
from abenext_engage.live_phone_policy import defaults

class AuthorizationTests(unittest.TestCase):
    def test_signed_site_route_and_limits(self):
        now=dt.datetime(2026,12,3,tzinfo=dt.timezone.utc)
        grant={"product":"abenext_engage","site":"example.invalid","route_digest":"a"*64,
            "not_before":now.isoformat(),"expires":(now+dt.timedelta(hours=1)).isoformat(),
            "directions":["incoming"],"max_daily_calls":2,"max_seconds":60,"artifacts":False}
        issuer=Ed25519PrivateKey.generate()
        pub=issuer.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        sig=issuer.sign(canonical(grant))
        self.assertEqual(verify_grant(grant,sig,pub,"example.invalid","a"*64,now=now),grant)
        with self.assertRaises(ValueError):verify_grant(grant,sig,pub,"other.invalid","a"*64,now=now)
        with self.assertRaises(ValueError):verify_grant(grant,sig,pub,"example.invalid","a"*64,now=now+dt.timedelta(hours=1))
        with self.assertRaises(Exception):verify_grant({**grant,"artifacts":True},sig,pub,"example.invalid","a"*64,now=now)
        s=defaults();s.update(incoming=True,daily_calls=2,allowed_numbers=["+12025550101"])
        self.assertTrue(check_settings(grant,s))
        s["outgoing"]=True
        with self.assertRaises(ValueError):check_settings(grant,s)
