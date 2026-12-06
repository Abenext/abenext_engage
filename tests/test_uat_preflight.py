import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from release.uat_preflight import report

class PreflightTests(unittest.TestCase):
    def test_read_only_metadata_never_authorizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench=Path(tmp)
            app=bench/"apps"/"abenext_engage";app.mkdir(parents=True)
            site=bench/"sites"/"test.example";private=site/"private";private.mkdir(parents=True)
            (site/"site_config.json").write_text("not loaded")
            (bench/"sites"/"apps.txt").write_text("frappe\nabenext_engage\n")
            audio=private/"engage-transfer-audio";audio.mkdir(mode=0o700)
            key=private/"engage-live-artifact.key";key.write_bytes(b"x"*32);key.chmod(0o600)
            before={str(p.relative_to(bench)) for p in bench.rglob("*")}
            with patch("release.uat_preflight.git",side_effect=["a"*40,""]):
                result=report(bench,"test.example")
            self.assertTrue(result["checks"]["clean_checkout"])
            self.assertTrue(result["checks"]["artifact_key_metadata"])
            self.assertTrue(result["checks"]["protected_audio_directory"])
            self.assertFalse(result["checks"]["preferred_hold_sample_matches"])
            self.assertFalse(result["actual_uat_verified"])
            self.assertFalse(result["signed_entitlement_verified"])
            self.assertFalse(result["site_app_installation_verified"])
            self.assertEqual(result["provider_calls"],0)
            self.assertEqual(before,{str(p.relative_to(bench)) for p in bench.rglob("*")})
            self.assertNotIn("xxxxxxxx",str(result))
            with self.assertRaises(ValueError):report(bench,"../other")
