"""Follow-ups approved in advance: when they ring, when they stop, and what the list says."""
import datetime as dt
import unittest
from abenext_engage.auto_callback_policy import must_ask, outlook, slot

NOW = dt.datetime(2027, 1, 1, 6, 0, tzinfo=dt.timezone.utc)  # 11:00 in Karachi


def plan(minutes, moved=False):
    call = NOW + dt.timedelta(minutes=minutes)
    local = call.astimezone(dt.timezone(dt.timedelta(hours=5))).isoformat()
    return {"planned": call - dt.timedelta(hours=8) if moved else call, "call": call, "local": local}


class AutoCallbacks(unittest.TestCase):
    def test_slot(self):
        for minutes, is_open, expected in ((-10, True, "wait"), (0, True, "due"), (3, True, "due"), (30, True, "late"),
                                           (30, False, "missed"), (121, True, "missed")):
            self.assertEqual(slot(NOW - dt.timedelta(minutes=minutes), NOW, is_open), expected, minutes)

    def test_stops_after_two_unanswered_follow_ups(self):
        self.assertFalse(must_ask([]))
        self.assertFalse(must_ask(["No answer"]))
        self.assertTrue(must_ask(["No answer", "Busy"]))
        self.assertFalse(must_ask(["No answer", "Completed"]))

    def test_outlook_names_the_first_thing_to_do(self):
        ready = {"allowed": True, "live": True, "rule": True, "auto": False, "ask": False}
        text = lambda p, **kw: outlook(p, NOW, **{**ready, **kw})
        self.assertIn("step 2", text(plan(5), allowed=False)["call_note"])
        off = text(plan(180, moved=True), live=False)
        self.assertIn("Calling is off", off["call_note"])
        self.assertIn("1 Jan, 14:00 (working hours)", off["call_note"])
        self.assertFalse(off["call_can_approve"])
        self.assertTrue(text(plan(60))["call_can_approve"])
        self.assertEqual(text(plan(60), auto=True)["call_note"], "Will be called at 1 Jan, 12:00.")
        self.assertTrue(text(plan(60), auto=True, ask=True)["call_can_approve"])
        self.assertFalse(text(plan(60 * 48))["call_can_approve"])
        self.assertIn("passed", text(plan(-30))["call_note"])
        self.assertIn("next few minutes", text(plan(-30), auto=True)["call_note"])
        self.assertIn("mobile", text(None, problem="Save a valid international mobile number in Contacts.")["call_note"])


if __name__ == "__main__":
    unittest.main()
