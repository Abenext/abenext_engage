import tempfile
import unittest
from pathlib import Path
from abenext_engage.live_artifact_crypto import initialize,load_key,seal,unseal

class CryptoTests(unittest.TestCase):
    def test_roundtrip_binding_and_tamper(self):
        with tempfile.TemporaryDirectory() as p:
            self.assertEqual(initialize(p),"initialized")
            key=load_key(p)
            self.assertEqual(initialize(p),"preserved")
            self.assertEqual(load_key(p),key)
            cipher=seal(p,"in:1","transcript",b"private conversation")
            self.assertNotIn(b"private conversation",cipher)
            self.assertEqual(unseal(p,"in:1","transcript",cipher),b"private conversation")
            for req,field,data in (("in:2","transcript",cipher),("in:1","summary",cipher),("in:1","transcript",cipher[:-1]+bytes([cipher[-1]^1]))):
                with self.assertRaises(Exception):unseal(p,req,field,data)
            with self.assertRaises(ValueError):unseal(p,"in:1","transcript","legacy plaintext")
    def test_missing_key_not_replaced(self):
        with tempfile.TemporaryDirectory() as p:
            Path(p,"engage-live-ledger.sqlite3").touch()
            with self.assertRaises(ValueError):initialize(p)
