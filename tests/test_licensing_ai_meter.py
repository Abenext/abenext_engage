import unittest
from abenext_engage.usage_policy import ai_units_for_responses, ai_units_from_result, gemini_token_pair

class RegistryMeterTests(unittest.TestCase):
    def test_rounding_per_request(self):
        for tokens,units in [(0,1),(1,1),(999,1),(1000,1),(1001,2),(2000,2)]:
            self.assertEqual(ai_units_for_responses([{"input_tokens":tokens,"output_tokens":0}]),units)
        self.assertEqual(ai_units_for_responses([{"input_tokens":100,"output_tokens":100},{"input_tokens":100,"output_tokens":100}]),2)
    def test_missing_usage_is_unknown(self):
        for data in [None,[],[None],[{"input_tokens":-1,"output_tokens":10}],[{"input_tokens":1,"output_tokens":True}]]:
            self.assertIsNone(ai_units_for_responses(data))
        self.assertIsNone(ai_units_from_result({"verified":True,"turns":["a","b"],"usage_responses":[{"input_tokens":1,"output_tokens":1}]}))
        self.assertIsNone(ai_units_from_result({"verified":False,"usage":{"input_tokens":100,"output_tokens":100}}))
    def test_gemini_thinking_tokens(self):
        pair=gemini_token_pair({"promptTokenCount":900,"candidatesTokenCount":50,"totalTokenCount":1100,"thoughtsTokenCount":150})
        self.assertEqual(pair,{"input_tokens":900,"output_tokens":200})
        self.assertEqual(ai_units_for_responses([pair]),2)
        self.assertIsNone(gemini_token_pair({"promptTokenCount":900,"candidatesTokenCount":50,"totalTokenCount":940}))
    def test_voice_batch(self):
        p={"input_tokens":100,"output_tokens":50}
        self.assertEqual(ai_units_from_result({"verified":True,"turns":["a","b"],"usage_responses":[p,p]}),2)
        self.assertIsNone(ai_units_from_result({"verified":True,"turns":["a","b"],"usage_responses":[p,None]}))
