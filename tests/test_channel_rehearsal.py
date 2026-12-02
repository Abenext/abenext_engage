import unittest
from abenext_engage.channel_rehearsal import rehearse
from abenext_engage.channel_send import send_once,request_for
import json

class RehearsalTests(unittest.TestCase):
    def test_all_channels(self):
        source={"status":"Ready for Preview","language":"English","source_type":"FAQ","question":"Fictional callback test","content":"Test answer"}
        for channel in ("website","whatsapp","messenger","instagram","telegram"):
            result=rehearse(channel,"English",source)
            self.assertTrue(result["passed"])
            self.assertEqual(result["external_dispatches"],0)
            self.assertFalse(result["persisted"])
            self.assertIn("Offline route: FAQ match",result["checks"])
    def test_messenger_request(self):
        p={"channel":"messenger","account":"123","token":"dummy-access"}
        req=request_for(p,"456")
        self.assertTrue(req.full_url.endswith("/123/messages"))
        body=json.loads(req.data)
        self.assertEqual(body["messaging_type"],"RESPONSE")
        self.assertEqual(body["recipient"],{"id":"456"})
        self.assertNotIn(p["token"],req.full_url)
