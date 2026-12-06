import hashlib
import tempfile
import unittest
from pathlib import Path
from abenext_engage.transfer_audio_bundle import review,approved_assets,scripts
from abenext_engage.transfer_draft_policy import defaults
from abenext_engage.transfer_carrier_plan import mapping_digest
from release.generate_hold_draft import generate

class BundleTests(unittest.TestCase):
    def test_bound_assets_and_revocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"engage-transfer-audio";root.mkdir(mode=0o700)
            cfg={**defaults(),"enabled":True,"triggers":["human_requested","complex_query"],
                "destinations":[{"kind":"mobile","label":"Test","destination":"+12025550103"}]}
            ctx={"settings":cfg,"mapping":{},"mapping_digest":mapping_digest(cfg,{}),
                "digest":"a"*64,"public_origin":"https://example.invalid"}
            entries={}
            for role in scripts(cfg,"Urdu"):
                # Synthetic fixture only, not reviewed speech.
                filename=role+".wav";digest=generate(root/filename)
                entries[role]={"filename":filename,"sha256":digest}
            manifest={"site":"example.invalid","route_digest":ctx["digest"],
                "mapping_digest":ctx["mapping_digest"],"language":"Urdu","assets":entries}
            result,assets=review(tmp,ctx,"Urdu",manifest)
            self.assertFalse(result["owner_approval_verified"])
            self.assertEqual(set(assets),{"hold","announcement","announcement_complex_query"})
            self.assertEqual(approved_assets(tmp,ctx,"Urdu",manifest,result["manifest_digest"]),assets)
            with self.assertRaises(ValueError):approved_assets(tmp,ctx,"Urdu",manifest,"0"*64)
            with self.assertRaises(ValueError):review(tmp,{**ctx,"digest":"b"*64},"Urdu",manifest)
            with self.assertRaises(ValueError):review(tmp,ctx,"English",manifest)
            with self.assertRaises(ValueError):review(tmp,ctx,"Urdu",{**manifest,"assets":{"hold":entries["hold"]}})
            (root/"hold.wav").write_bytes(b"changed")
            with self.assertRaises(ValueError):approved_assets(tmp,ctx,"Urdu",manifest,result["manifest_digest"])
