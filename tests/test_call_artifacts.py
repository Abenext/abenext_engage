import base64
import json
import tempfile
import unittest
import wave
from pathlib import Path
from abenext_engage.call_artifacts import Tracks,recording_policy,read_private_json,protected_exists,exact_paths
from abenext_engage.e1_review import database_evidence,summarize


class ArtifactTests(unittest.TestCase):
    def test_explicit_consent(self):
        self.assertEqual(recording_policy({}),(False,1))
        with self.assertRaises(ValueError):
            recording_policy({"recording_enabled":True})
        with self.assertRaises(ValueError):
            recording_policy({"artifact_retention_days":8})
        self.assertEqual(recording_policy({"recording_enabled":True,"recording_consent_confirmed":True}),(True,1))

    def test_private_tracks_and_default_off(self):
        with tempfile.TemporaryDirectory() as folder:
            result=Path(folder)/"test.json"
            chunk=base64.b64encode(bytes([255,127,0,128])).decode()
            off=Tracks(False)
            off.append("tester",chunk)
            self.assertEqual(off.write(result),[])
            on=Tracks(True)
            on.append("tester",chunk)
            on.append("agent_sent",chunk)
            self.assertEqual(on.write(result),["tester","agent_sent"])
            for path in Path(folder).glob("*.wav"):
                self.assertEqual(path.stat().st_mode&0o777,0o600)
                with wave.open(str(path),"rb") as audio:
                    self.assertEqual(audio.getframerate(),8000)
                    self.assertEqual(audio.getnframes(),4)

    def test_database_only_metadata(self):
        raw={"transcript":[{"text":"SECRET"}],"call_sid":"SECRET","usage":[{"secret":"SECRET"}],
             "recording_requested":True,"recording_tracks":["tester","SECRET"],"latency_ms":[100]}
        safe=database_evidence(raw)
        self.assertNotIn("SECRET",json.dumps(safe))
        self.assertEqual(summarize(json.dumps(safe))["artifact_metadata"]["transcript_entries"],1)

    def test_protected_file_checks(self):
        with tempfile.TemporaryDirectory() as folder:
            paths=exact_paths(folder,"abcdef0123")
            self.assertFalse(protected_exists(paths["evidence"]))
            paths["evidence"].symlink_to(Path(folder)/"other")
            with self.assertRaises(ValueError):
                protected_exists(paths["evidence"])
            with self.assertRaises(OSError):
                read_private_json(paths["evidence"])
