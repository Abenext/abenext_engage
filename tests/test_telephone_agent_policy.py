import unittest
import datetime as dt
from abenext_engage.telephone_agent_policy import build
from abenext_engage.gemini_policy import MODELS, VOICES

class SavedAgentTests(unittest.TestCase):
    def test_binding(self):
        a={"name":"abcdefghij","status":"Draft","provider_connection":"klmnopqrst","language":"Urdu"}
        c={"name":"klmnopqrst","status":"Draft","voice_provider":"Twilio","connection_type":"Voice API"}
        s={"ai_provider":"Google Gemini","ai_model":MODELS[0],"ai_voice":VOICES[0]}
        carrier={"sid":"AC"+"0"*32,"token":"x"*32,"calling_number":"+12025550101"}
        p={"agent":a["name"],"connection":c["name"],"mode":"E1_TEST","authorized":True,"consent_confirmed":True,"provider_budget_confirmed":True,
           "expires_utc":"2030-01-01T01:00:00+00:00","from_number":carrier["calling_number"],"to_number":"+12025550102",
           "account_sid":carrier["sid"],"model":s["ai_model"],"voice":s["ai_voice"],"language":"Urdu",
           "public_base":"https://test.example.invalid","max_seconds":90,"port":8765,"gemini_telephone_authorized":True}
        now=dt.datetime(2030,1,1,tzinfo=dt.timezone.utc)
        result=build(p,a,c,s,carrier,"x"*32,now)
        self.assertEqual(result["auth_token"],carrier["token"])
        self.assertFalse(result["recording_enabled"])
        for change in ({"agent":"different"},{"from_number":"+12025550103"},{"voice":"other"},{"authorized":False}):
            with self.assertRaises(ValueError):
                build({**p,**change},a,c,s,carrier,"x"*32,now)
