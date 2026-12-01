import unittest
from unittest.mock import MagicMock
from abenext_engage.ai_profile_policy import validate,read_account
from abenext_engage.gemini_policy import validate_key
class Profiles(unittest.TestCase):
    def test_new_gemini_key_format(self):
        self.assertEqual(validate_key(" AQ."+"x"*30+" "), "AQ."+"x"*30)
        with self.assertRaises(ValueError): validate_key("AQ.\n"+"x"*30)
    def test_local_metadata_only(self):
        values={"key":"","endpoint":"http://localhost:11434","model":"local-model","voice":""}
        self.assertEqual(validate("Ollama",values),values)
        self.assertFalse(read_account("Ollama","")["verified"])
        with self.assertRaises(ValueError): validate("Ollama",{**values,"endpoint":"http://user:secret@localhost"})
    def test_fixed_origin(self):
        opener=MagicMock()
        response=opener.open.return_value.__enter__.return_value
        response.status=200
        response.read.return_value=b'{"data":[]}'
        self.assertTrue(read_account("OpenAI","x"*32,opener)["verified"])
        request=opener.open.call_args.args[0]
        self.assertEqual(request.full_url,"https://api.openai.com/v1/models")
        self.assertEqual(request.get_method(),"GET")
