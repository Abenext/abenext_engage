import unittest
from abenext_engage.transfer_draft_policy import defaults
from abenext_engage.transfer_review_flow import ReviewState,review_turn,review_announcement,review_result

class TransferReviewTests(unittest.TestCase):
    def setUp(self):
        self.settings={**defaults(),"enabled":True,"destinations":[{"kind":"mobile","label":"Support","destination":"+12025550101"}]}
    def test_two_clarifications(self):
        state,result=review_turn(self.settings,ReviewState(),"unrecognized")
        self.assertEqual(result["action"],"clarify")
        state,result=review_turn(self.settings,state,"unrecognized")
        self.assertEqual(result["action"],"preview_announcement")
        self.assertEqual(state.stage,"announcement")
    def test_immediate_reasons(self):
        for reason in ("human_requested","no_answer","complex_query"):
            state,result=review_turn(self.settings,ReviewState(),reason)
            self.assertEqual(state.reason,reason)
            self.assertEqual(result["action"],"preview_announcement")
    def test_understood_resets(self):
        state,_=review_turn(self.settings,ReviewState(),"unrecognized")
        state,_=review_turn(self.settings,state,"understood")
        self.assertEqual(state.failed_attempts,0)
    def test_disabled_and_excluded(self):
        for settings in ({**self.settings,"enabled":False},{**self.settings,"triggers":["human_requested"]}):
            _,result=review_turn(settings,ReviewState(),"no_answer")
            self.assertFalse(result["handover_available"])
    def test_announcement_order(self):
        state,_=review_turn(self.settings,ReviewState(),"no_answer")
        with self.assertRaises(ValueError):review_result(state,"representative_answered")
        for event in ("failed","interrupted"):
            resumed,result=review_announcement(state,event)
            self.assertEqual(resumed.stage,"conversation")
            self.assertFalse(result["handover_available"])
        next_state,result=review_announcement(state,"completed")
        self.assertEqual(result["action"],"handover_requires_authorized_runtime")
        _,result=review_result(next_state,"representative_answered")
        self.assertEqual(result["action"],"preview_ai_exit")
        resumed,result=review_result(next_state,"busy")
        self.assertEqual(resumed.stage,"conversation")
        self.assertTrue(result["callback_requires_request"])
