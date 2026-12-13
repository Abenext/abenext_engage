import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
from update_policy import new_journal, journal
from recovery_report import report


class RecoveryReportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.private = Path(tmp.name)
        self.root = new_journal(self.private)
        self.site = "erp.example.com"
        self.previous = "a" * 40
        self.target = "b" * 40
        journal(self.root, "begin", site=self.site,
                previous_commit=self.previous, commit=self.target)

    def check(self, current):
        return report(self.private, self.root.name, self.site, current)

    def test_before_backup(self):
        result = self.check(self.previous)
        self.assertFalse(result["backup_completed"])
        self.assertEqual(result["checkout_state"], "previous")

    def test_failed_after_checkout(self):
        for event in ("backup_completed", "checkout_update_started", "checkout_updated", "failed"):
            journal(self.root, event)
        result = self.check(self.target)
        self.assertTrue(result["backup_completed"])
        self.assertFalse(result["maintenance_completed"])
        self.assertFalse(result["automatic_restore"])
        self.assertEqual(result["checkout_state"], "target")

    def test_success_not_live_acceptance(self):
        journal(self.root, "backup_completed")
        journal(self.root, "maintenance_completed")
        result = self.check(self.target)
        self.assertTrue(result["maintenance_completed"])
        self.assertFalse(result["live_acceptance"])

    def test_unexpected_revision(self):
        self.assertEqual(self.check("c" * 40)["checkout_state"], "unexpected")

    def test_wrong_site(self):
        with self.assertRaises(ValueError):
            report(self.private, self.root.name, "other.example.com", self.target)

    def test_traversal(self):
        with self.assertRaises(ValueError):
            report(self.private, "../outside", self.site, self.target)

    def test_partial_journal(self):
        with (self.root / "journal.jsonl").open("a") as stream:
            stream.write('{"event":')
        with self.assertRaises(ValueError):
            self.check(self.target)

    def test_symlink_journal(self):
        path = self.root / "journal.jsonl"
        path.unlink()
        path.symlink_to(self.private / "outside")
        with self.assertRaises(OSError):
            self.check(self.target)


if __name__ == "__main__":
    unittest.main()
