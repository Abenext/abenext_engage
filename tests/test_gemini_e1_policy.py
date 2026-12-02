import datetime as dt
import unittest
from abenext_engage.e1_policy import validate_config, evidence_status
from abenext_engage.gemini_policy import MODELS, VOICES

def config():
    return {"mode":"E1_TEST","authorized":True,"consent_confirmed":True,"provider_budget_confirmed":True,
            "expires_utc":"2030-01-01T01:00:00+00:00","from_number":"+12025550101","to_number":"+12025550102",
            "account_sid":"AC"+"0"*32,"auth_token":"x"*32,"gemini_api_key":"x"*32,"ai_provider":"Google Gemini",
            "gemini_telephone_authorized":True,"public_base":"https://test.example.invalid","max_seconds":90,
            "port":8765,"model":MODELS[0],"voice":VOICES[0],"recording_enabled":False,"language":"Urdu"}

class GeminiProofTest(unittest.TestCase):
    def test_policy(self):
        now=dt.datetime(2030,1,1,tzinfo=dt.timezone.utc)
        self.assertEqual(validate_config(config(),now)["ai_provider"],"Google Gemini")
        for change in ({"gemini_telephone_authorized":False},{"recording_enabled":True,"recording_consent_confirmed":True,"gemini_artifacts_authorized":False},
                       {"max_seconds":91},{"ai_provider":"unknown"},{"gemini_api_key":"bad"}):
            with self.assertRaises(ValueError):
                validate_config({**config(),**change},now)
    def test_evidence(self):
        data={"carrier_status":"completed","ai_provider":"Google Gemini","input_frames":2,"audio_frames":2,
              "completed_turns":1,"acknowledged_frames":1,"relay_completed":True}
        self.assertEqual(evidence_status(data),"Completed")
        self.assertEqual(evidence_status({**data,"acknowledged_frames":0}),"Failed")
        self.assertEqual(evidence_status({**data,"relay_completed":False}),"Failed")
        self.assertEqual(evidence_status({**data,"carrier_status":"unknown"}),"Uncertain")
