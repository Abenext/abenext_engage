import asyncio
import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import AsyncMock
from abenext_engage.chat_test_policy import prepare

spec=importlib.util.spec_from_file_location("chat_test",Path(__file__).resolve().parents[1]/"media/chat_test.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.label="TEST-AI-"+"a"*32
        self.source={"name":"abcdef0123","title":"Test","source_type":"FAQ","language":"English",
                     "question":"Code?","content":"Blue seven","status":"Ready for Preview","modified":"revision"}
        self.history={"mode":"AI test","session_label":self.label,"language":"English","knowledge_source":"abcdef0123",
                      "source_modified":"revision","ai_model":"gpt-realtime","turn_number":1,"question":"Code?","answer":"Blue seven"}

    def make(self,source=None,history=None):
        return prepare(self.label,"English","Repeat code",source or self.source,history or [],"gpt-realtime")

    def test_software_reference_uses_shared_knowledge_policy(self):
        source={**self.source,"source_type":"Software Documentation","content":"Printer configuration requires a driver."}
        self.assertEqual(self.make(source=source)["source"]["content"],source["content"])
        with self.assertRaises(ValueError):
            self.make(source={**source,"status":"Archived"})

    def test_public_modes_exclude_reviewed_source(self):
        from abenext_engage.chat_test_policy import prepare_selected
        result=prepare_selected(self.label,"English","What is ERP?",None,[],"gemini-2.5-flash",public_mode="web")
        self.assertEqual(result["public_mode"],"web")
        self.assertNotIn("source",result)
        self.assertEqual(result["previous_turns"],[])
        with self.assertRaises(ValueError):
            prepare_selected(self.label,"English","What is ERP?",self.source,[],"gemini-2.5-flash",public_mode="web")

    def test_memory_bound(self):
        payload=self.make(history=[self.history])
        self.assertEqual(payload["previous_turns"][0]["answer"],"Blue seven")
        for change in ({"source_modified":"other"},{"session_label":"TEST-other"},{"ai_model":"other"}):
            with self.assertRaises(ValueError):
                self.make(history=[{**self.history,**change}])
        with self.assertRaises(ValueError):
            self.make(history=[self.history]*3)
        with self.assertRaises(ValueError):
            self.make(source={**self.source,"status":"Draft"})

    def test_text_only_protocol(self):
        ws=AsyncMock()
        ws.recv.side_effect=[json.dumps(x) for x in [
          {"type":"session.updated","session":{"model":"gpt-realtime","output_modalities":["text"],"tools":[]}},
          {"type":"response.created","response":{"id":"r"}},
          {"type":"response.output_text.delta","response_id":"r","delta":"Blue seven"},
          {"type":"response.done","response":{"id":"r","status":"completed"}}]]
        self.assertEqual(asyncio.run(module.generate(ws,self.make())),{"answer":"Blue seven","usage":None})
        self.assertEqual([json.loads(c.args[0])["type"] for c in ws.send.await_args_list],
                         ["session.update","conversation.item.create","response.create"])
