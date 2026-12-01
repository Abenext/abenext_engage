import asyncio
import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import AsyncMock
from abenext_engage.ai_policy import DEFAULTS, validate_settings, validate_key, session_update, matches_session

spec=importlib.util.spec_from_file_location("ai_session_test",Path(__file__).resolve().parents[1]/"media/ai_session_test.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def event():
    return {"type":"session.updated","session":{"type":"realtime","model":"gpt-realtime",
            "audio":{"input":{"format":{"type":"audio/pcmu"},"turn_detection":None},
            "output":{"format":{"type":"audio/pcmu"},"voice":"marin"}}}}


class AITests(unittest.TestCase):
    def test_configuration(self):
        self.assertEqual(validate_settings(DEFAULTS),DEFAULTS)
        for change in ({"realtime_model":"unknown"},{"voice":"unknown"},{"api_key":"secret"}):
            with self.assertRaises(ValueError):
                validate_settings({**DEFAULTS,**change})
        with self.assertRaises(ValueError):
            validate_key("sk-\ninvalid")

    def test_effective_session(self):
        self.assertTrue(matches_session(event(),"gpt-realtime","marin"))
        self.assertFalse(matches_session(event(),"gpt-realtime","cedar"))
        self.assertFalse(matches_session(event(),"gpt-realtime-2.1","marin"))

    def test_only_configuration_event_sent(self):
        ws=AsyncMock()
        ws.recv.side_effect=[json.dumps({"type":"session.created"}),json.dumps(event())]
        self.assertTrue(asyncio.run(module.negotiate(ws,"gpt-realtime","marin")))
        ws.send.assert_awaited_once_with(json.dumps(session_update("marin")))
        ws.reset_mock()
        ws.recv.side_effect=[json.dumps({"type":"error","error":{"message":"private"}})]
        self.assertFalse(asyncio.run(module.negotiate(ws,"gpt-realtime","marin")))
