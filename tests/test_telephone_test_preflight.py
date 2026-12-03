import importlib.util
from pathlib import Path
import unittest
from contextlib import asynccontextmanager

spec=importlib.util.spec_from_file_location("telephone_test_preflight",Path(__file__).resolve().parents[1]/"media/telephone_test_preflight.py")
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

class PreflightTests(unittest.IsolatedAsyncioTestCase):
    async def test_metadata_and_session_only(self):
        calls=[]
        def account(sid,token):
            calls.append("account");return {"state":"Account access verified"}
        def number(sid,token,n):
            calls.append("number");return {"verified":True}
        @asynccontextmanager
        async def connect(key):
            calls.append("connect");yield object()
        async def configure(ai,config):
            calls.append("configure")
            self.assertNotIn("inputAudioTranscription",config["setup"])
            self.assertNotIn("outputAudioTranscription",config["setup"])
        from abenext_engage.gemini_policy import MODELS
        data={"carrier":{"sid":"AC"+"a"*32,"token":"b"*32,"calling_number":"+12025550101"},
              "ai":{"model":next(iter(MODELS)),"voice":"Charon","language":"Urdu","key":"fictional"}}
        result=await module.check(data,account,number,connect,configure)
        self.assertTrue(all(result.values()))
        self.assertEqual(calls,["account","number","connect","configure"])
        calls.clear()
        result=await module.check(data,lambda *args:{"state":"Unverified"},number,connect,configure)
        self.assertFalse(any(result.values()))
        self.assertEqual(calls,[])
