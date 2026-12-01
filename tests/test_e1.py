import datetime as dt
import importlib.util
import tempfile
import unittest
from pathlib import Path
from abenext_engage.e1_policy import test_allowed, evidence_status, validate_config

spec = importlib.util.spec_from_file_location("proof_media", Path(__file__).resolve().parents[1] / "media/proof.py")
media = importlib.util.module_from_spec(spec)
spec.loader.exec_module(media)


class PolicyTests(unittest.TestCase):
    def test_gate(self):
        self.assertTrue(test_allowed(1, ["frappe", "abenext_engage"], "Administrator"))
        for args in [(0, ["frappe", "abenext_engage"], "Administrator"),
                     (True, ["frappe", "abenext_engage"], "Administrator"),
                     (1, ["frappe", "abenext_engage", "erpnext"], "Administrator"),
                     (1, ["frappe", "abenext_engage"], "Guest")]:
            self.assertFalse(test_allowed(*args))

    def test_outcomes(self):
        self.assertEqual(evidence_status({"carrier_status": "unknown"}), "Uncertain")
        self.assertEqual(evidence_status({"carrier_status": "busy"}), "Failed")
        self.assertEqual(evidence_status({"carrier_status": "completed"}), "Failed")
        self.assertEqual(evidence_status({"carrier_status": "completed", "audio_frames": 2, "latency_ms": [500]}), "Completed")

    def test_config(self):
        now = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
        c = dict(mode="E1_TEST", authorized=True, consent_confirmed=True, provider_budget_confirmed=True,
                 expires_utc=(now + dt.timedelta(hours=1)).isoformat(),
                 from_number="+15005550006", to_number="+15005550009", account_sid="AC"+"0"*32,
                 auth_token="x"*32, openai_api_key="x"*32, public_base="https://example.invalid",
                 max_seconds=90, port=8765, model="gpt-realtime", voice="marin")
        self.assertEqual(validate_config(c, now), c)
        for bad in [dict(authorized=False), dict(consent_confirmed=False), dict(max_seconds=121),
                    dict(public_base="http://example.invalid"), dict(expires_utc=now.isoformat())]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_config({**c, **bad}, now)

    def test_stream_binding(self):
        c = {"account_sid": "AC-test"}
        start = {"callSid": "CA-test", "accountSid": "AC-test", "streamSid": "MZ-test",
                 "customParameters": {"proof": "once"},
                 "mediaFormat": {"encoding": "audio/x-mulaw", "sampleRate": 8000, "channels": 1}}
        self.assertTrue(media.authorized_start(start, c, "CA-test", "once"))
        self.assertFalse(media.authorized_start(start, c, "CA-other", "once"))
        self.assertFalse(media.authorized_start(start, c, "CA-test", "replay"))
        self.assertFalse(media.authorized_start({**start, "mediaFormat": {}}, c, "CA-test", "once"))

    def test_xml_and_stop(self):
        xml = media.twiml({"public_base": "https://example.invalid"}, "once")
        self.assertIn("wss://example.invalid/engage-e1/media", xml)
        self.assertIn("No audio recording", xml)
        self.assertTrue(media.STOP.fullmatch("Please stop."))
        self.assertTrue(media.STOP.fullmatch("کال بند کریں"))
        self.assertFalse(media.STOP.fullmatch("Please don't stop"))

    def test_private_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "proof.json"
            media.write_evidence(path, {"status": "test"})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            media.write_evidence(path, {"status": "finished"})
            self.assertIn("finished", path.read_text())


if __name__ == "__main__":
    unittest.main()
