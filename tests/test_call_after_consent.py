"""After the caller presses 1: the length limit, the ready route and the reason when it fails."""
import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path
from abenext_engage import call_problems
from abenext_engage.gemini_telephone_session import Bridge, MAX_CALL_SECONDS, relay


class Ai:
    def __init__(self):
        self.sent = []
        self.ready = False

    async def send(self, value):
        self.sent.append(json.loads(value))

    async def recv(self):
        if not self.ready:
            self.ready = True
            return json.dumps({"setupComplete": {}})
        await asyncio.sleep(3600)


class Phone:
    async def receive_json(self):
        return {"event": "stop", "streamSid": "MZ" + "0" * 32}

    async def send_json(self, value):
        pass


class AfterConsent(unittest.IsolatedAsyncioTestCase):
    async def test_licensed_call_may_be_longer_than_ninety_seconds(self):
        for seconds in (60, 91, 300, MAX_CALL_SECONDS):
            await relay(Phone(), Ai(), Bridge("MZ" + "0" * 32), {"setup": {}}, seconds=seconds, licensed=True)
        for seconds, licensed in ((91, False), (MAX_CALL_SECONDS + 1, True)):
            with self.assertRaises(ValueError):
                await relay(Phone(), Ai(), Bridge("MZ" + "0" * 32), {"setup": {}}, seconds=seconds, licensed=licensed)

    async def test_caller_does_not_wait_for_a_fresh_check(self):
        from media.live_production import Production, RECENT
        from abenext_engage.live_artifact_crypto import initialize
        from abenext_engage.live_phone_policy import defaults
        checks = []

        async def source():
            checks.append(1)
            route = {"authorized": True, "public_origin": "https://voice.example.invalid", "digest": "d" * 64,
                     "settings": defaults(), "account_sid": "AC" + "b" * 32, "auth_token": "t" * 32,
                     "calling_number": "+12025550199"}
            return {"route": route, "expires": time.time() + 60}
        with tempfile.TemporaryDirectory() as folder:
            Path(folder).chmod(0o700)
            initialize(Path(folder))
            service = Production(folder, "voice.example.invalid", source)
            await service.recent()
            await service.recent()
            self.assertEqual(len(checks), 1)
            await service.current()  # starting a call always checks
            self.assertEqual(len(checks), 2)
            service.loaded -= RECENT + 1
            await service.recent()
            self.assertEqual(len(checks), 3)
            (Path(folder) / "engage-live-stop").touch()
            with self.assertRaises(PermissionError):
                await service.recent()

    def test_reason_never_repeats_provider_words(self):
        from websockets.exceptions import ConnectionClosedError
        from websockets.frames import Close
        for said, code in (("API key not valid: SECRET", "ai_key"), ("You exceeded your current quota", "ai_quota"),
                           ("models/x is not found", "ai_model"), ("", "ai_ended")):
            found = call_problems.media("ai_relay", ConnectionClosedError(Close(1008, said), None))
            self.assertEqual(found, code)
            self.assertNotIn("SECRET", call_problems.text(found))
        self.assertEqual(call_problems.media("ai_relay", OSError()), "ai_connect")
        self.assertEqual(call_problems.media("carrier_signature", ValueError()), "signature")
        self.assertEqual(call_problems.text(None), "")


if __name__ == "__main__":
    unittest.main()
