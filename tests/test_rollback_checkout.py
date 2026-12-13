import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
from rollback_checkout import eligible


class RollbackEligibilityTests(unittest.TestCase):
    def setUp(self):
        self.state = {
            "backup_completed": True,
            "maintenance_completed": False,
            "checkout_state": "target",
            "previous_commit": "a" * 40,
            "target_commit": "b" * 40,
            "last_event": "failed",
        }

    def test_failed_update(self):
        self.assertEqual(eligible(self.state), "a" * 40)

    def test_interrupted_checkout(self):
        for event in ("checkout_update_started", "checkout_updated"):
            self.assertEqual(eligible({**self.state, "last_event": event}), "a" * 40)

    def test_no_backup(self):
        with self.assertRaises(RuntimeError):
            eligible({**self.state, "backup_completed": False})

    def test_completed_update(self):
        with self.assertRaises(RuntimeError):
            eligible({**self.state, "maintenance_completed": True})

    def test_wrong_revision(self):
        for state in ("previous", "unexpected"):
            with self.assertRaises(RuntimeError):
                eligible({**self.state, "checkout_state": state})

    def test_same_revision(self):
        with self.assertRaises(RuntimeError):
            eligible({**self.state, "previous_commit": self.state["target_commit"]})

    def test_ambiguous_recovery(self):
        for event in ("begin", "backup_completed", "structural_checks_passed",
                      "checkout_rollback_started", "checkout_rollback_failed"):
            with self.assertRaises(RuntimeError):
                eligible({**self.state, "last_event": event})


if __name__ == "__main__":
    unittest.main()
