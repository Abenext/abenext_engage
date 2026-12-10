import json
import unittest
from abenext_engage.selected_chat_policy import profile_payload,bound_session
from media.selected_chat import run

class Response:
    status=200
    def __init__(self,value):self.value=value
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n):return json.dumps(self.value).encode()
class Opener:
    def __init__(self,data):self.data=data;self.requests=[]
    def open(self,request,timeout):self.requests.append(request);return Response(self.data)
class SelectedChatTests(unittest.TestCase):
    def test_session_binding(self):
        label="TEST-AI-"+"a"*32
        self.assertNotEqual(bound_session(label,"abcdefghij","OpenAI","gpt-realtime","1"),bound_session(label,"abcdefghij","OpenAI","gpt-realtime","2"))
    def test_claude(self):
        config=profile_payload("Anthropic Claude",{"key":"dummy-secret","model":"claude-test","endpoint":""},{})
        o=Opener({"stop_reason":"end_turn","content":[{"type":"text","text":"Blue seven"}],"usage":{"input_tokens":20,"output_tokens":3}})
        r=run(config,{"model":"claude-test","language":"English","question":"Code?","source":{"content":"Blue seven"}},"Be concise",o)
        self.assertEqual(r["answer"],"Blue seven")
        self.assertEqual(r["usage"]["input_tokens"],20)
        self.assertNotIn("tools",json.loads(o.requests[0].data))
    def test_gemini_same_provider_reference_chat(self):
        config={"provider":"Google Gemini","model":"gemini-2.5-flash","key":"AIza"+"x"*35}
        o=Opener({"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"Blue seven"}]}}],
                  "usageMetadata":{"promptTokenCount":20,"candidatesTokenCount":3,"totalTokenCount":23}})
        result=run(config,{"model":config["model"],"language":"English","question":"Code?","source":{"content":"Blue seven"}},"",o)
        self.assertEqual(result["answer"],"Blue seven")
        self.assertTrue(o.requests[0].full_url.startswith("https://generativelanguage.googleapis.com/"))
        self.assertNotIn("tools",json.loads(o.requests[0].data))

    def test_public_search_only_sends_question(self):
        config={"provider":"Google Gemini","model":"gemini-2.5-flash","key":"AIza"+"x"*35}
        source="https://example.com/reference"
        o=Opener({"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"Public answer"}]},
                    "groundingMetadata":{"groundingChunks":[{"web":{"uri":source}}]}}]})
        payload={"model":config["model"],"language":"English","question":"What is ERP?","public_mode":"web","previous_turns":[{"question":"PRIVATE"}]}
        result=run(config,payload,"",o)
        body=json.loads(o.requests[0].data)
        self.assertEqual(body["tools"],[{"google_search":{}}])
        self.assertNotIn("PRIVATE",json.dumps(body))
        self.assertIn(source,result["answer"])
        with self.assertRaises(ValueError):run(config,{**payload,"source":{"content":"PRIVATE"}},"",o)
        with self.assertRaises(ValueError):run(config,payload,"PRIVATE",o)

    def test_gateway(self):
        endpoint="http://127.0.0.1:11434"
        config=profile_payload("Ollama",{"endpoint":endpoint,"key":"","model":"test:latest"},{"Ollama":endpoint})
        r=run(config,{"model":"test:latest","question":"Code?"},"",Opener({"done":True,"done_reason":"stop","message":{"role":"assistant","content":"Blue seven"},"prompt_eval_count":10,"eval_count":3}))
        self.assertEqual(r["usage"],{"input_tokens":10,"output_tokens":3})
        with self.assertRaises(ValueError):profile_payload("Ollama",{"endpoint":endpoint,"key":"","model":"test:latest"},{})
