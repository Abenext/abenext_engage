import unittest
from abenext_engage.transfer_draft_policy import defaults
from abenext_engage.transfer_review_plan import (
    PlaybackReview,playback_review,preview_groups,HandoverReview,preview_outcome,preview_handover_metadata
)

class TransferPlanTests(unittest.TestCase):
    def setUp(self):
        self.settings={**defaults(),"enabled":True,"destinations":[
            {"kind":"mobile","label":"Support","destination":"+12025550101"},
            {"kind":"3cx","label":"Desk","destination":"desk-101"},
            {"kind":"landline","label":"Office","destination":"+12025550102"}]}
    def test_mark_after_clear_is_not_playback_completion(self):
        state=playback_review(PlaybackReview(),"queued","announcement-1")
        self.assertEqual(playback_review(state,"mark","other"),state)
        self.assertEqual(playback_review(state,"mark","announcement-1").stage,"review_complete")
        cleared=playback_review(state,"clear")
        self.assertEqual(playback_review(cleared,"mark","announcement-1").stage,"cancelled")
    def test_bounded_sequential(self):
        self.assertEqual(preview_groups(self.settings,remaining_seconds=50,leg_limit=3),((0,),(1,)))
        self.assertEqual(preview_groups(self.settings,remaining_seconds=24,leg_limit=3),())
        self.assertEqual(preview_groups(self.settings,remaining_seconds=90,leg_limit=1),((0,),))
    def test_round_robin_and_parallel(self):
        self.assertEqual(preview_groups({**self.settings,"strategy":"round_robin"},round_robin_index=2,remaining_seconds=50,leg_limit=3),((2,),(0,)))
        s={**self.settings,"strategy":"simultaneous"}
        self.assertEqual(preview_groups(s,remaining_seconds=25,leg_limit=3),((0,1,2),))
        self.assertEqual(preview_groups(s,remaining_seconds=25,leg_limit=2),())
        self.assertEqual(preview_groups({**s,"enabled":False},remaining_seconds=90,leg_limit=3),())
    def test_busy_and_callback(self):
        state=preview_outcome(HandoverReview(),"ringing")
        state=preview_outcome(state,"busy")
        state=preview_outcome(state,"ringing")
        state=preview_outcome(state,"no_answer")
        state=preview_outcome(state,"destinations_exhausted")
        self.assertFalse(state.callback_requested)
        state=preview_outcome(state,"callback_accepted")
        self.assertTrue(state.callback_requested)
        meta=preview_handover_metadata(state,"no_answer")
        self.assertEqual(meta["attempt_count"],2)
        self.assertTrue(meta["review_only"])
        self.assertNotIn("phone",meta)
        with self.assertRaises(ValueError):preview_outcome(state,"ringing")
    def test_human_and_stop_terminal(self):
        state=preview_outcome(preview_outcome(HandoverReview(),"ringing"),"human_confirmed")
        self.assertEqual(state.stage,"human")
        with self.assertRaises(ValueError):preview_outcome(state,"ringing")
        stopped=preview_outcome(HandoverReview(),"stop")
        with self.assertRaises(ValueError):preview_outcome(stopped,"ringing")
