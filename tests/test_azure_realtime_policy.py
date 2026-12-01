import unittest
from abenext_engage.azure_realtime_policy import connection,confirmed_session

class AzureRealtimeTests(unittest.TestCase):
    def test_connection(self):
        url,headers=connection("https://test-resource.openai.azure.com/","my-deployment","marin","dummy-key-123")
        self.assertEqual(url,"wss://test-resource.openai.azure.com/openai/v1/realtime?model=my-deployment")
        self.assertEqual(headers,{"api-key":"dummy-key-123"})
    def test_reject_other_origins(self):
        for endpoint in ("http://test.openai.azure.com","https://test.openai.azure.com.evil.test","https://evil@test.openai.azure.com","https://test.openai.azure.com:443","https://test.openai.azure.com/path","https://test.openai.azure.com?x=1"):
            with self.assertRaises(ValueError):connection(endpoint,"test","marin","dummy-key")
    def test_missing_session(self):
        self.assertFalse(confirmed_session({},"marin"))
