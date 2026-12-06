import hashlib
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch
from release import provision_preferred_hold as p

class ProvisionTests(unittest.TestCase):
    def test_exact_asset_idempotent_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);private=root/"private";private.mkdir()
            source=root/"source.wav"
            with wave.open(str(source),"wb") as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(bytes(240000))
            with self.assertRaises(ValueError):p.provision(private,source)
            self.assertFalse((private/"engage-transfer-audio").exists())
            with patch.object(p,"SHA256",hashlib.sha256(source.read_bytes()).hexdigest()):
                result=p.provision(private,source)
                self.assertEqual(result["state"],"installed")
                self.assertFalse(result["live_enabled"])
                self.assertFalse(result["bundle_approval_verified"])
                dest=private/"engage-transfer-audio"/p.FILENAME
                self.assertEqual(dest.stat().st_mode&0o777,0o600)
                self.assertEqual(dest.read_bytes(),source.read_bytes())
                self.assertEqual(p.provision(private,source)["state"],"already_present")
                dest.write_bytes(b"existing")
                with self.assertRaises(ValueError):p.provision(private,source)
                self.assertEqual(dest.read_bytes(),b"existing")
                dest.unlink();dest.symlink_to(source)
                with self.assertRaises(OSError):p.provision(private,source)
