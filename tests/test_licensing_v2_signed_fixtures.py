"""Official signed API v2 fixtures from abenext-platform 3e87e73e95aadac7914a24cb13b40dd1e5bce1c7.

The test-only key is never included in application trust configuration.
"""
import json
import unittest
from pathlib import Path
from abenext_engage import engage_license_client as lc

FIX = {p.stem: json.loads(p.read_text()) for p in (Path(__file__).parent / "licensing_v2_fixtures").glob("*.json")}
KEYS = {FIX["test-keys"]["kid"]: FIX["test-keys"]["public_key"]}
NOW = FIX["test-keys"]["fixed_now"]
ME = lc.Installation("abenext_engage","client.example.com","6f1c2a9e-3b7d-4c51-9a2e-0d4f8b7c6a15")

class SignedFixtures(unittest.TestCase):
    def test_request_signatures(self):
        for name in ("grant-request","entitlement-request","settle-request"):
            with self.subTest(name=name):
                f=FIX[name]
                raw,headers=lc.signed_request(json.loads(f["raw_body"]),"ABX-LIC-0000000001",FIX["test-keys"]["hmac_secret"])
                self.assertEqual(raw,f["raw_body"].encode())
                self.assertEqual(headers,f["headers"])

    def test_entitlement_active_and_expiry(self):
        e=FIX["entitlement-response"]["entitlement"]
        self.assertEqual(lc.evaluate_entitlement(e,KEYS,ME,now=NOW).state,"active")
        self.assertTrue(lc.evaluate_entitlement(e,KEYS,ME,now=NOW+6*86400).needs_refresh)
        self.assertEqual(lc.evaluate_entitlement(e,KEYS,ME,now=NOW+7*86400+1).reason,"entitlement_stale")
        self.assertEqual(lc.evaluate_entitlement(e,KEYS,ME,now=NOW-3600,last_seen_issued_at=NOW).reason,"clock_invalid")

    def test_entitlement_wrong_identity_and_key(self):
        e=FIX["entitlement-response"]["entitlement"]
        for me in (lc.Installation("abenext_connect",ME.site_domain,ME.installation_id),lc.Installation(ME.product,"other.example.com",ME.installation_id),lc.Installation(ME.product,ME.site_domain,"other")):
            self.assertEqual(lc.evaluate_entitlement(e,KEYS,me,now=NOW).state,"read_only")
        self.assertEqual(lc.evaluate_entitlement(e,{},ME,now=NOW).state,"read_only")

    def test_read_only_and_grace(self):
        self.assertEqual(lc.evaluate_entitlement(FIX["entitlement-read-only"]["entitlement"],KEYS,ME,now=NOW).state,"read_only")
        self.assertTrue(lc.evaluate_entitlement(FIX["entitlement-grace"]["entitlement"],KEYS,ME,now=NOW+86400).renew_reminder)
        self.assertEqual(lc.evaluate_entitlement(FIX["entitlement-grace"]["entitlement"],KEYS,ME,now=NOW+4*86400).state,"read_only")

    def test_grant_bindings_and_revocation(self):
        g=FIX["grant-response"]["grant"]
        p=g["payload"]
        kw=dict(feature=p["feature"],action=p["action"],operation_id=p["operation_id"],scope=p["scope_digest"],payload=p["payload_digest"],current_epoch=p["revocation_epoch"])
        self.assertEqual(lc.check_grant(g,KEYS,ME,now=NOW+10,**kw)["units"],300)
        for changes in ({"current_epoch":4},{"payload":"0"*64},{"scope":"0"*64},{"operation_id":"other-op-123"},{"feature":"engage.messages"},{"action":"receive"}):
            with self.assertRaises(lc.LicenceCheckError):lc.check_grant(g,KEYS,ME,now=NOW+10,**{**kw,**changes})
        with self.assertRaises(lc.LicenceCheckError):lc.check_grant(g,KEYS,ME,now=p["expires_at"]+1,**kw)
        with self.assertRaises(lc.LicenceCheckError):lc.check_grant(FIX["grant-tampered"]["grant"],KEYS,ME,now=NOW+10,**kw)

    def test_production_rejects_test_key(self):
        with self.assertRaises(ValueError):lc.v2_trusted_keys([{"kid":FIX["test-keys"]["kid"],"alg":"Ed25519","status":"active","public_key":FIX["test-keys"]["public_key"]}])
