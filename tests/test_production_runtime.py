import tempfile
import time
import unittest
from pathlib import Path
from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_phone_policy import defaults
from media.live_production import Production

class ProductionRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_state_and_end_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);initialize(root)
            route={"authorized":True,"digest":"a"*64,"agent":"agent","revision":"b"*32,"account_sid":"AC"+"c"*32,"auth_token":"d"*32,
                   "calling_number":"+12025550101","public_origin":"https://voice.example.invalid","settings":{**defaults(),"outgoing":True}}
            async def source():return {"route":route,"expires":time.time()+100}
            p=Production(root,"voice.example.invalid",source)
            await p.current()
            self.assertFalse((await p.state())["dispatch_available"])
            p.serving=True
            self.assertTrue((await p.state())["dispatch_available"])
            req="out:"+"f"*32
            p.ledger.reserve(req,route["digest"],"outgoing","+12025550102",route["settings"])
            p.ledger.bind(req,"CA"+"e"*32)
            self.assertFalse((await p.state())["dispatch_available"])
            result=await p.command({"action":"end","request":req,"confirmation":"END_KNOWN_LIVE_CALL"})
            self.assertTrue(result["stop_requested"])
            self.assertFalse(result["carrier_termination_confirmed"])
            self.assertTrue((await p.state())["active"][0]["end_requested"])
            (root/"engage-live-stop").write_text("stopped")
            with self.assertRaises(PermissionError):await p.current()
            self.assertFalse((await p.state())["live_enabled"])
