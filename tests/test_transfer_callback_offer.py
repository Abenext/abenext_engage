import asyncio
import io
import time
import unittest
import wave
from unittest.mock import AsyncMock,patch
from abenext_engage.live_phone_policy import defaults
from abenext_engage.transfer_callback_offer import approval_digest,offer_callback,offer_text

class CallbackOfferTests(unittest.IsolatedAsyncioTestCase):
    async def test_explicit_choice_and_changed_audio(self):
        out=io.BytesIO()
        with wave.open(out,"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(bytes(320))
        raw=out.getvalue();when=int(time.time())+300
        route={"digest":"a"*64,"language":"Urdu","settings":{**defaults(),"outgoing":True}}
        context={"peer":"+12025550101","due_at":when,"audio":raw,
            "approval_digest":approval_digest(when,"Urdu",raw)}
        stream="MZ"+"b"*32;request="out:"+"c"*32;sid="CA"+"d"*32
        ws=AsyncMock()
        for digit,expected in (("1","accepted"),("2","declined"),("0","stopped")):
            ws.receive_json.return_value={"event":"dtmf","streamSid":stream,"dtmf":{"digit":digit}}
            with patch("abenext_engage.transfer_callback_offer._previous",return_value=("human_requested",3,"busy")),patch("abenext_engage.transfer_callback_offer.play",new_callable=AsyncMock,return_value=True),patch("abenext_engage.transfer_callback_offer.append_observation"),patch("abenext_engage.transfer_callback_offer.record_callback_evidence") as record:
                result=await offer_callback(object(),ws,request,sid,stream,route,
                    AsyncMock(return_value=context),asyncio.get_running_loop().time()+30,lambda:False)
                self.assertEqual(result,expected)
                self.assertEqual(record.call_count,1 if digit=="0" else 2)
        with self.assertRaises(ValueError):
            await offer_callback(object(),ws,request,sid,stream,route,
                AsyncMock(return_value={**context,"due_at":when+60}),asyncio.get_running_loop().time()+30,lambda:False)

    def test_appointment_text_preserves_seconds(self):
        self.assertIn("00:00:01 UTC",offer_text(1767225601,"English"))
