import tempfile
import unittest
from pathlib import Path
from abenext_engage.acceptance_policy import endpoints,phases


class AcceptanceTests(unittest.TestCase):
    def test_phase_inventory(self):
        self.assertEqual([r["phase"] for r in phases()],list(range(1,11)))

    def test_api_inventory(self):
        entries=endpoints(Path(__file__).resolve().parents[1]/"abenext_engage")
        self.assertIn(("usage_api","report","GET"),entries)
        self.assertIn(("chat_test_api","ask","POST"),entries)
        self.assertIn(("execution_api","enqueue","POST"),entries)
        self.assertNotIn(("proof","run","POST"),entries)

    def test_guest_whitelist_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder)/"api.py").write_text('@frappe.whitelist(methods=["GET"],allow_guest=True)\ndef exposed(): pass\n')
            with self.assertRaises(RuntimeError):
                endpoints(folder)
