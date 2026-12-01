import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from abenext_engage.e1_policy import attempt_lock, load_config

spec = importlib.util.spec_from_file_location("security_media", Path(__file__).resolve().parents[1] / "media/proof.py")
media = importlib.util.module_from_spec(spec)
spec.loader.exec_module(media)


class StreamSecurityTests(unittest.TestCase):
    def setUp(self):
        self.c = {"account_sid": "AC-test", "public_base": "https://example.invalid"}
        self.validator = Mock()
        self.validator.validate.side_effect = lambda url, params, sig: url == "https://example.invalid/engage-e1/media" and sig == "synthetic-valid"
        self.gate = media.StreamGate(self.c, "one-time", self.validator)
        self.start = {"callSid": "CA-test", "accountSid": "AC-test", "streamSid": "MZ-test",
                      "customParameters": {"proof": "one-time"},
                      "mediaFormat": {"encoding": "audio/x-mulaw", "sampleRate": 8000, "channels": 1}}

    def test_unsigned_and_invalid_signature_denied(self):
        self.assertFalse(self.gate.handshake(""))
        self.validator.validate.assert_not_called()
        self.assertFalse(self.gate.handshake("wrong"))
        self.assertTrue(self.gate.handshake("synthetic-valid"))

    def test_signature_validator_failure_denied(self):
        self.validator.validate.side_effect = RuntimeError("failure")
        self.assertFalse(self.gate.handshake("synthetic-valid"))

    def test_single_stream_claim_after_parallel_handshakes(self):
        self.assertTrue(self.gate.handshake("synthetic-valid"))
        self.assertTrue(self.gate.handshake("synthetic-valid"))
        self.assertTrue(self.gate.claim(self.start, "CA-test"))
        self.assertFalse(self.gate.claim(self.start, "CA-test"))
        self.assertFalse(self.gate.handshake("synthetic-valid"))

    def test_wrong_or_malformed_start_does_not_consume_claim(self):
        for start in (None, [], {"customParameters": []}, {**self.start, "mediaFormat": None},
                      {**self.start, "accountSid": "other"}, {**self.start, "customParameters": {"proof": "wrong"}}):
            self.assertFalse(self.gate.claim(start, "CA-test"))
        self.assertFalse(self.gate.claim(self.start, "CA-other"))
        self.assertTrue(self.gate.claim(self.start, "CA-test"))

    def test_overlapping_lock_and_release(self):
        with tempfile.TemporaryDirectory() as directory:
            with attempt_lock(directory):
                with self.assertRaisesRegex(RuntimeError, "active"):
                    with attempt_lock(directory):
                        self.fail("second lock acquired")
            with attempt_lock(directory):
                self.assertTrue((Path(directory) / "engage-e1.lock").is_file())

    def test_lock_rejects_symlink_and_wide_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "engage-e1.lock"
            target = Path(directory) / "unrelated"
            target.write_text("retain")
            p.symlink_to(target)
            with self.assertRaises(OSError):
                with attempt_lock(directory):
                    self.fail("symlink accepted")
            p.unlink()
            p.write_text("")
            p.chmod(0o644)
            with self.assertRaises(RuntimeError):
                with attempt_lock(directory):
                    self.fail("unsafe lock accepted")
            self.assertEqual(target.read_text(), "retain")

    def test_config_rejects_symlink_and_fifo(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "config"
            target = Path(directory) / "unrelated"
            target.write_text("{}")
            p.symlink_to(target)
            with self.assertRaises(OSError):
                load_config(p)
            p.unlink()
            os.mkfifo(p, 0o600)
            with self.assertRaises(ValueError):
                load_config(p)
