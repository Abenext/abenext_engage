import json
import unittest
from abenext_engage.usage_policy import token_pair,call_meter,aggregate,estimate,stored_call_meter
from abenext_engage.e1_review import database_evidence


class UsageTests(unittest.TestCase):
    def test_unknown_and_zero_distinct(self):
        self.assertIsNone(token_pair({}))
        self.assertIsNone(token_pair({"input_tokens":True,"output_tokens":2}))
        self.assertIsNone(token_pair({"input_tokens":2,"output_tokens":3,"total_tokens":6}))
        self.assertEqual(token_pair({"input_tokens":0,"output_tokens":0}),{"input_tokens":0,"output_tokens":0})
        report=aggregate([],[])
        self.assertIsNone(report["voice_minutes"])
        self.assertIsNone(report["chat_input_tokens"])

    def test_call_snapshot_and_partial_tokens(self):
        data={"carrier_status":"completed","duration_seconds":"90",
              "usage":[{"input_tokens":100,"output_tokens":20,"total_tokens":120,"secret":"PRIVATE"},None],
              "transcript":[{"text":"PRIVATE"}]}
        safe=database_evidence(data)
        self.assertNotIn("PRIVATE",json.dumps(safe))
        meter=stored_call_meter(json.dumps(safe))
        self.assertEqual(meter["voice_seconds"],90)
        self.assertEqual(meter["missing_responses"],1)
        self.assertEqual(meter["input_tokens"],100)
        result=aggregate([{"metrics_json":json.dumps(safe)}],[{"usage_json":'{"input_tokens":40,"output_tokens":5}'},{"usage_json":None}])
        self.assertEqual(result["voice_minutes"],"1.5000")
        self.assertEqual(result["chat_usage_records"],1)
        self.assertEqual(result["chat_records"],2)
        self.assertFalse(result["complete_billing"])
        self.assertIsNone(call_meter({"carrier_status":["bad"],"duration_seconds":2})["voice_seconds"])

    def test_estimate_decimal_and_bounds(self):
        out=estimate("USD","1.5","0.10","1000000","2.00","500000","4")
        self.assertEqual(out["total_estimate"],"4.150000")
        self.assertIsNone(out["actual_charges"])
        for args in [("USD","-1","1","0","0","0","0"),("USD","1","1","1.5","0","0","0"),("usd","1","1","0","0","0","0")]:
            with self.assertRaises(ValueError):
                estimate(*args)
        self.assertFalse(aggregate([{}]*1001,[])["available"])

    def test_invalid_stored_status(self):
        self.assertIsNone(stored_call_meter(json.dumps({'carrier_status': [], 'test_usage': {'voice_seconds':90}}))['voice_seconds'])
