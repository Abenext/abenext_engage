"""A call nobody answers leads to exactly one new follow-up and never to a call."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from abenext_engage.unanswered_policy import choice, follow_up_id, next_due

UTC = dt.timezone.utc


class UnansweredFollowUps(unittest.TestCase):
    def test_next_due_uses_contact_timezone(self):
        late = dt.datetime(2026, 12, 31, 20, 30, tzinfo=UTC)  # already 1 January in Karachi
        self.assertEqual(next_due("next_day", "Asia/Karachi", late), ("2027-01-02", "10:00:00"))
        self.assertEqual(next_due("next_day", "UTC", late), ("2027-01-01", "10:00:00"))
        self.assertEqual(next_due("3h", "Asia/Karachi", late), ("2027-01-01", "04:30:00"))
        self.assertEqual(next_due("1h", "UTC", late), ("2026-12-31", "21:30:00"))

    def test_clock_change_moves_to_a_valid_hour(self):
        before = dt.datetime(2026, 3, 8, 6, 30, tzinfo=UTC)  # 01:30 in New York, 02:30 does not exist
        self.assertEqual(next_due("1h", "America/New_York", before), ("2026-03-08", "03:30:00"))

    def test_choice_and_identity(self):
        self.assertEqual(choice(None), "next_day")
        self.assertEqual(choice("off"), "off")
        self.assertEqual(choice("5h"), "next_day")
        with self.assertRaises(ValueError):
            next_due("off", "UTC", dt.datetime.now(UTC))
        self.assertEqual(follow_up_id("out:" + "a" * 32), follow_up_id("out:" + "a" * 32))
        for bad in ("in:CA" + "a" * 32, "out:short", None):
            with self.assertRaises(ValueError):
                follow_up_id(bad)

    def test_ledger_reports_only_confirmed_results_once(self):
        from abenext_engage.live_call_ledger import Ledger
        from abenext_engage.live_phone_policy import defaults
        settings = {**defaults(), "outgoing": True}
        with tempfile.TemporaryDirectory() as folder:
            Path(folder).chmod(0o700)
            ledger, request, sid = Ledger(folder), "out:" + "b" * 32, "CA" + "c" * 32
            ledger.note_contact(request, "0123456789")
            self.assertEqual(ledger.finished_contact_calls(), [])
            ledger.reserve(request, "d" * 64, "outgoing", "+12025550101", settings)
            ledger.bind(request, sid)
            ledger.uncertain(request)
            self.assertEqual(ledger.finished_contact_calls(), [])
            ledger.finish(request, sid, "no-answer")
            self.assertEqual(ledger.finished_contact_calls(),
                             [{"request": request, "contact": "0123456789", "terminal": "no-answer"}])
            ledger.forget_contact_call(request)
            self.assertEqual(ledger.finished_contact_calls(), [])

    def test_commercial_calls_follow_the_saved_number_policy(self):
        from abenext_engage.execution_policy import callback_number_policy
        manual = {"settings": {"outgoing_mode": "manual"}}
        self.assertTrue(callback_number_policy({**manual, "authorization_mode": "central"}))
        self.assertFalse(callback_number_policy({**manual, "authorization_mode": "local-owner"}))


if __name__ == "__main__":
    unittest.main()
