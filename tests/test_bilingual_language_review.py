import unittest
from unittest.mock import patch
from abenext_engage.live_language_review import enabled,instruction,Monitor

class BilingualReviewTests(unittest.TestCase):
    def test_bilingual_policy_and_observation(self):
        route={"bilingual_language_review":True,"language":"English + Urdu","settings":{"transcript":True}}
        self.assertTrue(enabled(route))
        self.assertIn("Never infer a country",instruction(route))
        for bad in ({**route,"language":"English"},{**route,"settings":{"transcript":False}}):
            self.assertFalse(enabled(bad))
            with self.assertRaises(ValueError):instruction(bad)
        m=Monitor(object())
        with patch("abenext_engage.live_language_review.detect",side_effect=[{"language":"ur"},{"language":"ur"},{"language":"fr"},{"language":"en"},{"language":"en"}]):
            m.observe("Sample long enough");self.assertIsNone(m.confirmed)
            m.observe("Sample long enough");self.assertEqual(m.confirmed,"ur")
            m.observe("Sample long enough");m.observe("Sample long enough");self.assertEqual(m.confirmed,"ur")
            m.observe("Sample long enough");self.assertEqual(m.confirmed,"en")
