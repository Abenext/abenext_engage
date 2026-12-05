import base64
import datetime as dt
import json
import unittest
from pathlib import Path

# Public synthetic vector only. Private key discarded; never a trust anchor.
VECTOR=json.loads((Path(__file__).parent/"fixtures"/"engage_grant_contract.json").read_text())
NOW=dt.datetime.fromisoformat(VECTOR["message"]["grant"]["not_before"])
GRANT=VECTOR["message"]["grant"]

from abenext_engage.engage_license_client import accept_response
from abenext_engage.live_phone_policy import defaults

class SharedContractTests(unittest.TestCase):
    def setUp(self):
        self.options={**defaults(),"incoming":True,"outgoing":True,"max_seconds":90,"daily_calls":10,
                      "recording":True,"transcript":True,"automatic_summary":True,"retention_days":7}
    def accept(self,*,site=GRANT["site"],digest=GRANT["route_digest"],options=None,now=NOW,data=None):
        return accept_response(data or {"message":VECTOR["message"]},VECTOR["public_key"],
                               site,digest,options or self.options,now=now)
    def test_shared_public_vector(self):
        self.assertEqual(self.accept(),GRANT)
    def test_wrong_site_route_expiry_limits(self):
        for kwargs in ({"site":"other.invalid"},{"digest":"b"*64},
                       {"now":NOW+dt.timedelta(minutes=5)},
                       {"options":{**self.options,"daily_calls":11}}):
            with self.assertRaises(ValueError):self.accept(**kwargs)
    def test_modified_artifact_permission_is_not_signed(self):
        altered={**VECTOR["message"],"grant":{**GRANT,"artifacts":False}}
        with self.assertRaises(Exception):self.accept(data={"message":altered})
