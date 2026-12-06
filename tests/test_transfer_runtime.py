import asyncio
import unittest
from unittest.mock import AsyncMock,patch
from abenext_engage.transfer_runtime import TransferRuntime
from abenext_engage.live_call_ledger import Denied

class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_exclusive_handoff_and_resume_path(self):
        request="out:"+"a"*32;sid="CA"+"b"*32;stream="MZ"+"c"*32;digest="d"*64
        ctx={"transfer_authorized":True,"request":request,"parent_sid":sid,"digest":digest,
            "sequence":2,"settings":{"enabled":True,"triggers":["human_requested"]},
            "indices":(0,),"leg_limit":1,"handlers_ready":True,"remaining_seconds":10,
            "public_origin":"https://example.invalid"}
        load=AsyncMock(return_value=ctx)
        assets=AsyncMock(return_value={"announcement":(b"draft","hash"),"hold":(b"draft","hash")})
        evidence=AsyncMock(return_value={"parent_present":True,"fresh_authorization":True,
            "bridge_released":True,"settings":{}})
        carrier=AsyncMock()
        async def redirect(get):
            self.assertTrue((await get())["bridge_ready"])
            return {"submitted":True}
        carrier.redirect_transfer.side_effect=redirect
        socket=AsyncMock()
        socket.receive_json.return_value={"event":"stop","streamSid":stream}
        runtime=TransferRuntime(object(),carrier,load,assets,evidence)
        with patch("abenext_engage.transfer_runtime.hold_frames",return_value=(b"x"*160,)),patch("abenext_engage.transfer_runtime.play",new_callable=AsyncMock) as play,patch("abenext_engage.transfer_runtime.append_observation") as append,patch("abenext_engage.transfer_runtime.issue_resume",return_value="<Response/>") as resume:
            play.return_value=True
            self.assertTrue(await runtime.handoff(socket,request,sid,stream,{"digest":digest},asyncio.get_running_loop().time()+30,lambda:False))
            runtime.release_socket(request)
            self.assertEqual(play.await_count,2)
            self.assertEqual(append.call_count,2)
            self.assertEqual(await runtime.resume(ctx,"busy"),"<Response/>")
            self.assertEqual(resume.call_count,1)
            self.assertIn("Hangup",await runtime.resume(ctx,"busy"))
    async def test_denied_context_no_redirect(self):
        carrier=AsyncMock()
        runtime=TransferRuntime(object(),carrier,AsyncMock(return_value={}),AsyncMock(),AsyncMock())
        with self.assertRaises(Denied):
            await runtime.handoff(AsyncMock(),"request","sid","stream",{"digest":"digest"},asyncio.get_running_loop().time()+20,lambda:False)
        carrier.redirect_transfer.assert_not_awaited()

    async def test_human_handover_closes_old_media_only_after_release(self):
        ledger=AsyncMock()
        from unittest.mock import Mock
        ledger.close_media=Mock()
        runtime=TransferRuntime(ledger,None,None,None,None)
        request="out:"+"a"*32
        release=asyncio.Event();release.set()
        runtime.sessions[request]={"released":release,"confirmed":True,
            "stop":lambda:False,"retention_days":1}
        self.assertIn("Hangup",await runtime.resume({"request":request},"human_confirmed"))
        ledger.close_media.assert_called_once()
        self.assertEqual(ledger.close_media.call_args.args[0],request)
        self.assertEqual(runtime.sessions,{})

    async def test_simultaneous_group_records_actual_leg_count(self):
        request="out:"+"a"*32;sid="CA"+"b"*32;stream="MZ"+"c"*32;digest="d"*64
        ctx={"transfer_authorized":True,"request":request,"parent_sid":sid,"digest":digest,
            "sequence":2,"settings":{"enabled":True,"triggers":["human_requested"],"strategy":"simultaneous"},
            "indices":(0,1,2),"leg_limit":3,"handlers_ready":True,"remaining_seconds":10}
        carrier=AsyncMock()
        carrier.redirect_transfer.return_value={"submitted":True}
        socket=AsyncMock();socket.receive_json.return_value={"event":"stop","streamSid":stream}
        runtime=TransferRuntime(object(),carrier,AsyncMock(return_value=ctx),
            AsyncMock(return_value={"announcement":(b"draft","hash"),"hold":(b"draft","hash")}),None)
        with patch("abenext_engage.transfer_runtime.hold_frames",return_value=(b"x"*160,)),patch("abenext_engage.transfer_runtime.play",new_callable=AsyncMock,return_value=True),patch("abenext_engage.transfer_runtime.append_observation") as append:
            self.assertTrue(await runtime.handoff(socket,request,sid,stream,{"digest":digest},asyncio.get_running_loop().time()+30,lambda:False))
            self.assertEqual(append.call_args.args[-1],3)


    async def test_sequential_retry_once_after_verified_failure(self):
        from unittest.mock import Mock
        from abenext_engage.transfer_draft_policy import defaults
        from abenext_engage.transfer_carrier_plan import mapping_digest
        cfg={**defaults(),"enabled":True,"ring_timeout":10,"destinations":[
            {"kind":"mobile","label":"One","destination":"+12025550103"},
            {"kind":"landline","label":"Two","destination":"+12025550104"}]}
        req="out:"+"a"*32
        ctx={"request":req,"parent_sid":"CA"+"b"*32,"digest":"c"*64,
            "sequence":2,"indices":(0,),"leg_limit":2,"remaining_seconds":30,
            "settings":cfg,"mapping":{},"mapping_digest":mapping_digest(cfg,{}),
            "calling_number":"+12025550102","public_origin":"https://example.invalid",
            "sequential_retry":True}
        runtime=TransferRuntime(object(),None,AsyncMock(return_value=ctx),None,None)
        state={"context":ctx,"original_context":ctx,"attempted_indices":{0},
            "attempted_targets":{"+12025550103"},"stop":lambda:False,
            "deadline":asyncio.get_running_loop().time()+45}
        runtime.sessions[req]=state
        with patch("abenext_engage.transfer_runtime.append_observation",return_value=True) as append,patch("abenext_engage.transfer_runtime.claim_plan",return_value="<Response/>") as claim:
            self.assertEqual(await runtime.next_group(ctx,state,40),"<Response/>")
            self.assertEqual(state["context"]["indices"],(1,))
            self.assertEqual(state["context"]["sequence"],4)
            self.assertEqual(append.call_args.args[-2:],(4,1))
            self.assertEqual(claim.call_count,1)
            self.assertIsNone(await runtime.next_group(state["context"],state,30))
            self.assertEqual(claim.call_count,1)
