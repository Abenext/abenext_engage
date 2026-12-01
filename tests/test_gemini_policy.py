import json
import unittest
from unittest.mock import MagicMock
from abenext_engage.gemini_policy import model_read, MODELS, VOICES
from abenext_engage.ai_provider_policy import validate_preference
from abenext_engage.ai_policy import validate_settings

class GeminiTests(unittest.TestCase):
    def test_metadata_request(self):
        opener=MagicMock()
        response=opener.open.return_value.__enter__.return_value
        response.status=200
        response.read.return_value=json.dumps({"name":"models/"+MODELS[0]}).encode()
        key="A"*40
        result=model_read(key,MODELS[0],opener)
        self.assertTrue(result["verified"])
        request=opener.open.call_args.args[0]
        self.assertEqual(request.get_method(),"GET")
        self.assertNotIn(key,request.full_url)
        self.assertEqual(request.get_header("X-goog-api-key"),key)
        self.assertIsNone(request.data)
        response.read.return_value=b'{"name":"models/other"}'
        self.assertFalse(model_read(key,MODELS[0],opener)["verified"])
        with self.assertRaises(ValueError):
            model_read(key,"https://invalid.example",opener)
    def test_selection_not_openai_runtime(self):
        selection={"ai_provider":"Google Gemini","realtime_model":MODELS[0],"voice":VOICES[0]}
        self.assertEqual(validate_preference(selection),selection)
        with self.assertRaises(ValueError):
            validate_settings(selection)
