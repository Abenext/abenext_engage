import tempfile
import unittest
from pathlib import Path
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_phone_policy import defaults

class ObservationTests(unittest.TestCase):
    def test_matched_metadata_and_final_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger=Ledger(Path(tmp))
            request="out:"+"a"*32;sid="CA"+"b"*32
            ledger.reserve(request,"c"*64,"outgoing","+12025550101",{**defaults(),"outgoing":True})
            ledger.bind(request,sid)
            with self.assertRaises(Denied):ledger.observe_carrier(request,"CA"+"d"*32,"completed",12)
            with self.assertRaises(Denied):ledger.observe_carrier(request,sid,"in-progress",12)
            self.assertTrue(ledger.observe_carrier(request,sid,"ringing"))
            self.assertEqual(ledger.active_calls()[0]["carrier_status"],"ringing")
            self.assertIsNone(ledger.history()[0]["duration_seconds"])
            ledger.observe_carrier(request,sid,"completed",42)
            ledger.finish(request,sid,"completed")
            self.assertFalse(ledger.observe_carrier(request,sid,"in-progress"))
            ledger.observe_carrier(request,sid,"completed")
            row=ledger.history()[0]
            self.assertEqual(row["duration_seconds"],42)
            self.assertEqual(row["carrier_status"],"completed")
            self.assertNotIn("sid",row)
