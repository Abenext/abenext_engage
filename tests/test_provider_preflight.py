import importlib.util
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

spec = importlib.util.spec_from_file_location("provider_media", Path(__file__).resolve().parents[1] / "media/proof.py")
media = importlib.util.module_from_spec(spec)
spec.loader.exec_module(media)


class FakeAI:
    def __init__(self, event="session.updated"):
        self.event = event
        self.sent = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def send(self, value):
        self.sent.append(json.loads(value))

    async def recv(self):
        return json.dumps({"type": self.event})


class PreflightTests(unittest.IsolatedAsyncioTestCase):
    def client(self, status="active"):
        c = Mock()
        c.api.accounts.return_value.fetch.return_value = SimpleNamespace(status=status)
        return c

    def config(self):
        return {"account_sid": "AC-test", "voice": "marin"}

    async def test_preflight_never_dials_or_generates(self):
        client, ai = self.client(), FakeAI()
        out = await media.check_providers(self.config(), client, lambda c: ai)
        self.assertFalse(out["call_placed"])
        self.assertFalse(out["audio_sent"])
        self.assertFalse(out["number_authorization_verified"])
        self.assertFalse(out["cost_verified"])
        self.assertEqual([x["type"] for x in ai.sent], ["session.update"])
        client.calls.assert_not_called()
        client.calls.create.assert_not_called()

    async def test_inactive_account_blocks_ai(self):
        client, connector = self.client("suspended"), Mock()
        with self.assertRaises(RuntimeError):
            await media.check_providers(self.config(), client, connector)
        connector.assert_not_called()
        client.calls.create.assert_not_called()

    async def test_rejected_session_blocks(self):
        client, ai = self.client(), FakeAI("error")
        with self.assertRaises(RuntimeError):
            await media.check_providers(self.config(), client, lambda c: ai)
        client.calls.create.assert_not_called()
