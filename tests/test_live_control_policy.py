import tempfile
import unittest
from pathlib import Path
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_control import directory
from abenext_engage.live_phone_policy import defaults

class LiveControlTests(unittest.TestCase):
    def test_original_route_and_durable_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            private=Path(tmp);initialize(private);ledger=Ledger(private)
            r={"authorized":True,"digest":"a"*64,"account_sid":"AC"+"b"*32,"auth_token":"c"*32,
               "calling_number":"+12025550101","public_origin":"https://voice.example.invalid","settings":{**defaults(),"outgoing":True},"ai_key":"never archive"}
            ledger.archive_route(r)
            self.assertNotIn("ai_key",ledger.original_route(r["digest"]))
            self.assertNotIn(r["auth_token"].encode(),ledger.path.read_bytes())
            with self.assertRaises(Denied):ledger.archive_route({**r,"auth_token":"d"*32})
            request="out:"+"e"*32
            ledger.reserve(request,r["digest"],"outgoing","+12025550102",r["settings"])
            with self.assertRaises(Denied):ledger.request_end(request)
            ledger.bind(request,"CA"+"f"*32)
            self.assertTrue(ledger.request_end(request))
            self.assertTrue(ledger.end_requested(request))
            self.assertEqual(ledger.active_calls()[0]["end_requested"],1)
            self.assertTrue(directory(private,True).is_dir())
