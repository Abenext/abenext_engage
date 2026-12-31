"""A call nobody answers leads to exactly one new follow-up and never to a call."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from abenext_engage.unanswered_policy import choice, follow_up_id, next_due

UTC = dt.timezone.utc


class UnansweredFollowUps(unittest.TestCase):
    def test_next_due_is_in_working_hours_of_that_country(self):
        thursday = dt.datetime(2026, 12, 31, 16, 47, tzinfo=UTC)  # 21:47 in Karachi
        self.assertEqual(next_due("next_day", "Asia/Karachi", thursday), ("2027-01-01", "10:00:00"))
        self.assertEqual(next_due("1h", "Asia/Karachi", thursday), ("2027-01-01", "09:00:00"))
        # Friday and Saturday are the weekend in Riyadh, Saturday and Sunday in London.
        self.assertEqual(next_due("next_day", "Asia/Riyadh", thursday), ("2027-01-03", "10:00:00"))
        self.assertEqual(next_due("next_day", "Europe/London", thursday + dt.timedelta(days=1)), ("2027-01-04", "10:00:00"))
        self.assertEqual(next_due("next_day", "Asia/Karachi", thursday + dt.timedelta(days=2)), ("2027-01-04", "10:00:00"))
        self.assertEqual(next_due("1h", "America/New_York", thursday), ("2026-12-31", "12:47:00"))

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
