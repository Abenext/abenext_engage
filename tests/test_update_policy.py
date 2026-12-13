import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
from update_policy import revision, validate_scope, journal, new_journal


class UpdatePolicyTest(unittest.TestCase):
    def test_exact_revision(self):
        self.assertEqual(revision("a" * 40), "a" * 40)
        for value in ("main", "HEAD", "a" * 39, "z" * 40, None):
            with self.assertRaises(ValueError):
                revision(value)

    def test_isolated_consumer(self):
        validate_scope("erp.example.com", {"erp.example.com": ["frappe", "abenext_engage"],
                                           "other.example.com": ["frappe", "erpnext"]})

    def test_shared_checkout_refused(self):
        with self.assertRaises(RuntimeError):
            validate_scope("erp.example.com", {"erp.example.com": ["abenext_engage"],
                                               "other.example.com": ["abenext_engage"]})

    def test_owner_site_excluded(self):
        with self.assertRaises(PermissionError):
            validate_scope("abenext.com", {"abenext.com": ["abenext_engage"]})

    def test_missing_installation_refused(self):
        for inventory in ({}, {"erp.example.com": ["frappe"]}):
            with self.assertRaises(ValueError):
                validate_scope("erp.example.com", inventory)

    def test_journal_is_private_and_append_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = new_journal(tmp)
            journal(directory, "begin", commit="a"*40)
            journal(directory, "backup_completed")
            journal(directory, "failed", error_type="RuntimeError")
            path = directory / "journal.jsonl"
            events = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual([e["event"] for e in events], ["begin", "backup_completed", "failed"])
            self.assertEqual(directory.stat().st_mode & 0o077, 0)
            self.assertEqual(path.stat().st_mode & 0o077, 0)

    def test_journal_symlink_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = new_journal(tmp)
            target = Path(tmp) / "outside"
            target.write_text("unchanged")
            (directory / "journal.jsonl").symlink_to(target)
            with self.assertRaises(OSError):
                journal(directory, "begin")
            self.assertEqual(target.read_text(), "unchanged")


if __name__ == "__main__":
    unittest.main()
