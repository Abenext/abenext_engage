import io
import unittest
import wave
from abenext_engage.announcement_manager_policy import defaults
from abenext_engage.announcement_cloud_speech import plan,generate

class CloudSpeechTests(unittest.TestCase):
    def test_google_and_polly_review(self):
        g={"service_account":{"type":"service_account","token_uri":"https://oauth2.googleapis.com/token",
           "client_email":"test@project.iam.gserviceaccount.com","private_key":"-----BEGIN PRIVATE KEY-----\nfixture","project_id":"project"}}
        a={"region":"us-east-1","access_key":"AKIA"+"A"*16,"secret_key":"x"*40}
        out=io.BytesIO()
        with wave.open(out,"wb") as w:
            w.setparams((1,2,8000,0,"NONE","not compressed"));w.writeframes(bytes(16000))
        for provider,voice,c in (("Google Cloud","en-US-Neural2-A",g),("Amazon Polly","Joanna",a)):
            s={**defaults(),"provider":provider,"locale":"en-US","voice":voice}
            _,p=plan(s,"human_requested",c)
            self.assertTrue(p)
            def mock(credential,payload):return out.getvalue()
            r=generate(s,"human_requested",c,google=mock,polly=mock)
            self.assertEqual(r["seconds"],1);self.assertFalse(r["approved"])
        with self.assertRaises(ValueError):plan(s,"human_requested",{**a,"region":"evil.example"})
        with self.assertRaises(ValueError):plan({**s,"provider":"Google Cloud","voice":"en-US-Neural2-A"},"human_requested",{"service_account":{**g["service_account"],"token_uri":"https://evil.example"}})
