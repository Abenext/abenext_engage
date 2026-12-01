import unittest
from abenext_engage.telephone_contract import route,advance
from abenext_engage.provider_catalog import PROVIDERS

class TelephoneContractTests(unittest.TestCase):
    def test_all_providers_fail_closed(self):
        for provider in PROVIDERS[1:]:
            c={"name":"abcdefghij","voice_provider":provider,"connection_type":"Voice API","status":"Draft"}
            a={"provider_connection":c["name"],"ai_provider":"OpenAI","status":"Draft"}
            self.assertFalse(route(c,a,"inbound")["live_enabled"])
    def test_lifecycle(self):
        s={"call_id":"fictional","status":"reserved","event_ids":[]}
        event={"call_id":"fictional","status":"ringing","event_id":"e1"}
        s=advance(s,event)
        self.assertEqual(advance(s,event),s)
        s=advance(s,{**event,"status":"answered","event_id":"e2"})
        s=advance(s,{**event,"status":"completed","event_id":"e3"})
        self.assertEqual(advance(s,{**event,"status":"ringing","event_id":"e4"}),s)
        with self.assertRaises(ValueError):
            advance(s,{**event,"call_id":"different"})
