import unittest
from xml.etree.ElementTree import fromstring
from abenext_engage.conference_hold_review import review_plan,HOLD_HASH

class ConferenceHoldReviewTests(unittest.TestCase):
    def test_parent_wait_and_screened_participant(self):
        base="https://example.invalid"
        r=review_plan(base,"a"*32,HOLD_HASH,45)
        self.assertTrue(r["review_only"])
        self.assertFalse(r["live_enabled"])
        self.assertIsNone(r["representative_twiml"])
        parent=fromstring(r["parent_twiml"]).find("Dial/Conference")
        self.assertEqual(parent.get("startConferenceOnEnter"),"false")
        self.assertEqual(parent.get("maxParticipants"),"2")
        self.assertEqual(parent.get("record"),"do-not-record")
        self.assertEqual(parent.get("endConferenceOnExit"),"true")
        wait=fromstring(r["wait_twiml"])
        self.assertEqual(wait.find("Play").text,base+"/engage-live/hold-audio/"+HOLD_HASH+".wav")
        self.assertEqual(wait.find("Redirect").text,base+"/engage-live/conference-wait")
        confirmed=review_plan(base,"a"*32,HOLD_HASH,45,screened_choice=True)
        agent=fromstring(confirmed["representative_twiml"]).find("Dial/Conference")
        self.assertEqual(agent.text,parent.text)
        self.assertEqual(agent.get("startConferenceOnEnter"),"true")
        self.assertEqual(confirmed["provider_calls"],0)
    def test_invalid_inputs_denied(self):
        for args in [("http://example.invalid","a"*32,HOLD_HASH,45),
                     ("https://example.invalid","../room",HOLD_HASH,45),
                     ("https://example.invalid","a"*32,"0"*64,45),
                     ("https://example.invalid","a"*32,HOLD_HASH,91)]:
            with self.assertRaises(ValueError):review_plan(*args)
