import tempfile
import time
import unittest
from pathlib import Path
from abenext_engage.live_artifact_crypto import initialize
from abenext_engage.live_call_ledger import Ledger,Denied
from abenext_engage.live_phone_policy import defaults
from abenext_engage.transfer_history import append_observation,record_callback_evidence
from abenext_engage.transfer_callback_dispatch import dispatch_due

class CallbackTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        private=Path(tmp.name);initialize(private);self.ledger=Ledger(private)
        self.request="out:"+"a"*32;self.sid="CA"+"b"*32;self.digest="c"*64
        self.peer="+12025550101"
        settings={**defaults(),"outgoing":True}
        self.route={"authorized":True,"digest":self.digest,"account_sid":"AC"+"e"*32,
            "auth_token":"synthetic-fixture","calling_number":"+12025550102",
            "settings":settings,"public_origin":"https://example.invalid"}
        self.ledger.reserve(self.request,self.digest,"outgoing",self.peer,settings)
        self.ledger.bind(self.request,self.sid);self.ledger.archive_route(self.route)
        self.ledger.advance_consent(self.request,self.sid,self.digest,1)
        self.ledger.claim_media(self.ledger.issue_media(self.request,self.sid,self.digest),self.sid,self.digest)
        for seq,event,size in [(1,"announcement_completed",0),(2,"ringing",1),(3,"busy",0),(4,"unavailable",0)]:
            append_observation(self.ledger,self.request,self.sid,self.digest,"no_answer",event,seq,size)
        # Fake the due clock only at claim time, not the real offer boundary.
        self.due=time.time()+120
        record_callback_evidence(self.ledger,self.request,self.sid,self.digest,"no_answer",5,self.peer,
            evidence="callback_offer_completed",due_at=self.due)
        record_callback_evidence(self.ledger,self.request,self.sid,self.digest,"no_answer",6,self.peer,
            evidence="callback_accepted")
        self.ledger.finish(self.request,self.sid,"completed")
        self.ledger.close_media(self.request,time.time()+86400,None,None,None,False,{})
        self.calls=[];self.resolves=0;self.revoke=False
    async def resolve(self,request):
        self.resolves+=1
        return {"authorized":not(self.revoke and self.resolves>1),"peer":self.peer,"route":self.route}
    async def route(self):return self._route
    async def outgoing(self,request,peer,confirmation,*,carrier):
        self.calls.append((request,peer,confirmation))
        return {"submitted":True}
    async def test_once_and_revoke(self):
        from unittest.mock import patch
        # Use the test object as an injected fictional CallFlow.
        self._route=self.route
        del self.route
        # Keep resolve independent of the bound method.
        async def resolver(request):
            return {"authorized":True,"peer":self.peer,"route":self._route}
        with patch("abenext_engage.transfer_callback_dispatch.time.time",return_value=self.due+1):
            self.assertTrue((await dispatch_due(self.ledger,self.request,resolver,self,object()))["submitted"])
            with self.assertRaises(Denied):
                await dispatch_due(Ledger(self.ledger.private),self.request,resolver,self,object())
        self.assertEqual(len(self.calls),1)
    async def test_future_due_and_wrong_peer(self):
        self._route=self.route;del self.route
        async def resolver(request):
            return {"authorized":True,"peer":self.peer,"route":self._route}
        with self.assertRaises(Denied):
            await dispatch_due(self.ledger,self.request,resolver,self,object())
        self.assertEqual(self.calls,[])
