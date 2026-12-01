import json
import unittest

from abenext_engage.e1_review import summarize


class ReviewTests(unittest.TestCase):
    def test_summary_has_no_private_data(self):
        result = summarize(json.dumps({
            "carrier_status": "completed", "duration_seconds": "90",
            "latency_ms": [100, 300], "audio_frames": 22, "interruptions": 1,
            "call_sid": "PRIVATE-ID", "transcript": ["PRIVATE-TEXT"],
            "carrier_price": "-0.50", "cost_reconciled": True,
            "stop_requested": True, "error": "PRIVATE-ERROR",
        }))
        self.assertEqual(result["median_server_turn_ms"], 200)
        self.assertEqual(result["duration_seconds"], 90)
        self.assertTrue(result["stop_requested"])
        self.assertTrue(result["runtime_error_reported"])
        self.assertEqual(result["owner_acceptance"], "pending")
        self.assertEqual(result["cost_validation"], "manual_reconciliation_required")
        self.assertNotIn("PRIVATE", json.dumps(result))

    def test_missing_or_invalid_evidence(self):
        for value in (None, "", "[]", "null", "{", "x" * 2_000_001):
            self.assertFalse(summarize(value)["evidence_available"])

    def test_bad_metrics_are_unknown_not_zero(self):
        result = summarize(json.dumps({
            "carrier_status": ["private"], "latency_ms": [-1, True, "3", float("inf"), float("nan"), 300001],
            "duration_seconds": True, "interruptions": -1,
        }))
        self.assertEqual(result["carrier_status"], "unknown")
        self.assertIsNone(result["median_server_turn_ms"])
        self.assertIsNone(result["duration_seconds"])
        self.assertIsNone(result["interruptions"])
        self.assertEqual(result["latency_samples"], 0)
