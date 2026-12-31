"""Automatic calls only ring in working hours of the country being called."""
import datetime as dt
import unittest
from abenext_engage.calling_hours import DEFAULT, hours, is_open, next_open, zone_for
from abenext_engage.execution_policy import callback_result, central_callback_until, utc

UTC = dt.timezone.utc
RULE = {"rule_name": "Call back", "action_type": "Callback", "lead_minutes": 0, "max_retries": 2,
        "retry_minutes": 120, "status": "Draft"}
ROUTE = {"settings": {"max_seconds": 300}}


def record(day, clock):
    return {"status": "Pending", "contact_status": "Active", "due_date": day, "due_time": clock,
            "timezone": "Asia/Karachi", "commitment": ""}


class CallingHours(unittest.TestCase):
    def test_number_country_wins_over_a_wrong_contact_timezone(self):
        self.assertEqual(zone_for("+923001234567", "America/New_York"), "Asia/Karachi")
        self.assertEqual(zone_for("+971501234567", "Asia/Karachi"), "Asia/Dubai")
        self.assertEqual(zone_for("+12025550101", "America/Chicago"), "America/Chicago")
        with self.assertRaises(ValueError):
            zone_for("+12025550101", "")

    def test_every_country_timezone_exists(self):
        from zoneinfo import ZoneInfo
        from abenext_engage.calling_hours import COUNTRIES, WEEKEND
        for name in {*COUNTRIES.values(), *WEEKEND}:
            ZoneInfo(name)

    def test_open_only_on_working_days_and_hours(self):
        night = dt.datetime(2026, 12, 31, 16, 47, tzinfo=UTC)
        self.assertFalse(is_open(night, "Asia/Karachi", DEFAULT))
        self.assertTrue(is_open(night, "America/New_York", DEFAULT))
        self.assertEqual(next_open(night, "Asia/Karachi", DEFAULT), dt.datetime(2027, 1, 1, 4, tzinfo=UTC))
        # A call may start five minutes late, so nothing is planned for the last minutes.
        closing = dt.datetime(2026, 12, 31, 12, 57, tzinfo=UTC)
        self.assertEqual(next_open(closing, "Asia/Karachi", DEFAULT), dt.datetime(2027, 1, 1, 4, tzinfo=UTC))

    def test_saved_hours(self):
        self.assertEqual(hours("10-17"), (10, 17))
        for bad in (None, "", "18-9", "0-24", "x"):
            self.assertEqual(hours(bad), DEFAULT)

    def test_retry_after_two_hours_moves_to_next_morning(self):
        place = ("Asia/Karachi", DEFAULT)
        now = dt.datetime(2026, 12, 31, 9, 0, tzinfo=UTC)  # 14:00
        until = central_callback_until(record("2026-12-31", "14:00:00"), RULE, ROUTE, now, place)
        second = callback_result("no-answer", 1, RULE, now, until, 300, place)
        self.assertEqual(utc(second["scheduled_utc"]), now + dt.timedelta(hours=2))
        late = utc(second["scheduled_utc"]) + dt.timedelta(minutes=2)
        third = callback_result("no-answer", 2, RULE, late, until, 300, place)
        self.assertEqual(third["state"], "Retry scheduled")
        self.assertEqual(utc(third["scheduled_utc"]), dt.datetime(2027, 1, 1, 4, tzinfo=UTC))

    def test_weekend_retry_stays_inside_the_approval(self):
        place = ("Asia/Karachi", DEFAULT)
        now = dt.datetime(2027, 1, 2, 12, 0, tzinfo=UTC)  # Saturday 17:00, Sunday is off
        until = central_callback_until(record("2027-01-02", "17:00:00"), RULE, ROUTE, now, place)
        again = callback_result("busy", 1, RULE, now, until, 300, place)
        self.assertEqual(utc(again["scheduled_utc"]), dt.datetime(2027, 1, 4, 4, tzinfo=UTC))
        with self.assertRaises(PermissionError):
            central_callback_until(record("2027-01-04", "17:00:00"), RULE, ROUTE, now, place)


if __name__ == "__main__":
    unittest.main()
