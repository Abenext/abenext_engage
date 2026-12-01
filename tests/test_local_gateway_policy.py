import unittest
from abenext_engage.local_gateway_policy import validate_gateway,chat_request,chat_result

class GatewayTests(unittest.TestCase):
    def test_approved(self):
        for provider,path in (("Ollama","/api/chat"),("Custom AI Provider","/v1/chat/completions")):
            endpoint="http://127.0.0.1:11434"
            gateway=validate_gateway(provider,{"endpoint":endpoint,"key":"","model":"test:latest"},{provider:endpoint})
            url,headers,body=chat_request(gateway,"Be brief","Hello")
            self.assertEqual(url,endpoint+path)
            self.assertEqual(headers,{})
            self.assertFalse(body["stream"])
            self.assertNotIn("tools",body)
    def test_rejected(self):
        for endpoint in ("http://localhost:11434","http://127.0.0.1:22","http://127.0.0.1:11434/path","http://127.0.0.1:11434?x=1","http://169.254.169.254:1234","https://example.com:11434"):
            with self.assertRaises(ValueError):
                validate_gateway("Ollama",{"endpoint":endpoint,"key":"","model":"test"},{"Ollama":endpoint})
        with self.assertRaises(ValueError):
            validate_gateway("Ollama",{"endpoint":"http://127.0.0.1:11434","key":"","model":"test"},{})
    def test_result(self):
        self.assertEqual(chat_result("Ollama",{"done":True,"done_reason":"stop","message":{"role":"assistant","content":"Hello"}}),"Hello")
        self.assertEqual(chat_result("Custom AI Provider",{"choices":[{"finish_reason":"stop","message":{"role":"assistant","content":"Hi"}}]}),"Hi")
        with self.assertRaises(ValueError):
            chat_result("Ollama",{"done":True,"done_reason":"stop","message":{"role":"assistant","content":"Hi","tool_calls":[{}]}})
