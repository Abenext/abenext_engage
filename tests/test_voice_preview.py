import asyncio
import base64
import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import AsyncMock
from abenext_engage.ai_policy import DEFAULTS
from abenext_engage.voice_preview_policy import FORMAT, confirmed, check_output, wav_base64, validate_language

spec=importlib.util.spec_from_file_location("voice_preview",Path(__file__).resolve().parents[1]/"media/voice_preview.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class VoicePreviewTests(unittest.TestCase):
    def test_two_turns_same_session(self):
        events=[{"type":"session.updated","session":{"type":"realtime","model":DEFAULTS["realtime_model"],
                 "audio":{"input":{"format":FORMAT,"turn_detection":None},"output":{"format":FORMAT,"voice":DEFAULTS["voice"]}}}}]
        for ident in ("one","two"):
            events.extend([{"type":"response.created","response":{"id":ident}},
                           {"type":"response.output_audio.delta","response_id":ident,"delta":base64.b64encode(b"\\x00\\x00"*20).decode()},
                           {"type":"response.done","response":{"id":ident,"status":"completed"}}])
        ws=AsyncMock()
        ws.recv.side_effect=[json.dumps(event) for event in events]
        turns=asyncio.run(module.dialogue(ws,DEFAULTS,"English"))
        self.assertEqual(check_output({"verified":True,"turns":turns}),turns)
        self.assertEqual([json.loads(call.args[0])["type"] for call in ws.send.await_args_list],
                         ["session.update","conversation.item.create","response.create","conversation.item.create","response.create"])

    def test_invalid_output(self):
        with self.assertRaises(ValueError):
            wav_base64(b"")
        with self.assertRaises(ValueError):
            validate_language("custom")
        with self.assertRaises(ValueError):
            check_output({"verified":True,"turns":[]})
        self.assertFalse(confirmed({"type":"session.updated"},DEFAULTS))

    def test_error_stops_session(self):
        ws=AsyncMock()
        ws.recv.return_value=json.dumps({"type":"error"})
        with self.assertRaises(RuntimeError):
            asyncio.run(module.dialogue(ws,DEFAULTS,"Urdu"))
        self.assertEqual(ws.send.await_count,1)
