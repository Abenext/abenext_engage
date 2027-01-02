"""An outgoing call rings long enough to be answered, also in another country."""
import datetime as dt
import pathlib
import unittest
from abenext_engage.live_call_flow import RING_SECONDS
from abenext_engage.execution_policy import callback_result

RULE={"rule_name":"Call back","action_type":"Callback","lead_minutes":0,"max_retries":2,"retry_minutes":30,"status":"Draft"}
NOW=dt.datetime(2027,1,2,9,0,tzinfo=dt.timezone.utc)


class RingTime(unittest.TestCase):
    def test_rings_long_enough_and_within_the_time_kept_for_it(self):
        self.assertGreaterEqual(RING_SECONDS,40)
        self.assertLess(RING_SECONDS,60) # approval keeps max_seconds+60 for one call

    def test_one_value_everywhere(self):
        root=pathlib.Path(__file__).resolve().parents[1]
        for name in ("abenext_engage/live_carrier.py","abenext_engage/live_call_flow.py","media/live_production.py"):
            self.assertIn("RING_SECONDS",(root/name).read_text())
        self.assertNotIn('"Timeout":20',(root/"abenext_engage/live_carrier.py").read_text())

    def test_busy_and_no_answer_read_differently(self):
        until=(NOW+dt.timedelta(hours=5)).isoformat()
        say=lambda end:callback_result(end,1,RULE,NOW,until,300)["reason"]
        self.assertIn("busy",say("busy"))
        self.assertIn("not answered",say("no-answer"))
        self.assertLessEqual(max(len(say("busy")),len(say("no-answer"))),140)


if __name__=="__main__":unittest.main()
