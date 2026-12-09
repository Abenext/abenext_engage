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
        with self.assertRaises(ValueError):check_settings(grant,{**s,"max_seconds":300})
        s["outgoing"]=True
        with self.assertRaises(ValueError):check_settings(grant,s)

    def test_approval_digest_binds_number_policy_and_revision(self):
        from abenext_engage.live_authorization_policy import approval_digest
        s=defaults()
        s.update(incoming=True,incoming_mode="approved",allowed_numbers=["+12025550101"])
        original=approval_digest("example.invalid","a"*64,"b"*32,s)
        self.assertNotEqual(original,approval_digest("example.invalid","a"*64,"b"*32,{**s,"incoming_mode":"all"}))
        self.assertNotEqual(original,approval_digest("example.invalid","a"*64,"b"*32,{**s,"blocked_numbers":["+12025550102"]}))
        self.assertNotEqual(original,approval_digest("example.invalid","a"*64,"c"*32,s))
        self.assertNotEqual(original,approval_digest("other.invalid","a"*64,"b"*32,s))
        self.assertEqual(original,approval_digest("example.invalid","a"*64,"b"*32,dict(reversed(list(s.items())))))
