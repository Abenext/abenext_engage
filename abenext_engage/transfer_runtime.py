"""Opt-in live handoff between the existing AI relay, carrier and Dial action.

The factory caller supplies independently approved contexts and assets.
No default production registration, grant, contact resolver or secret.
Explicit DTMF 9 is the implemented trigger; model-based transfer evaluation
is not enabled. Only non-retaining calls and one destination per handoff.
"""
import asyncio
import hashlib
import math
from abenext_engage.live_call_ledger import Denied
from abenext_engage.transfer_history import append_observation
from abenext_engage.transfer_media import play
from abenext_engage.transfer_consent_assets import hold_frames
from abenext_engage.transfer_resume import issue_resume

class TransferRuntime:
    def __init__(self,ledger,carrier,load_context,load_assets,load_resume_evidence):
        self.ledger=ledger;self.carrier=carrier;self.load=load_context
        self.assets=load_assets;self.evidence=load_resume_evidence
        self.sessions={}
    async def handoff(self,ws,request,sid,stream,route,deadline,stop):
        """Exclusive old socket owner after relay shutdown.

        Keep socket open until provider stop after REST redirect, rather than
        locally closing Connect/Stream before submitting Dial. A stop event
        is only stream release evidence, not proof the caller is still present.
        """
        self.prune()
        if self.sessions or stop():raise Denied("Transfer already owned or stopped")
        state={"released":asyncio.Event(),"deadline":deadline,"stop":stop,"confirmed":False}
        self.sessions[request]=state
        try:
            ctx=await asyncio.wait_for(self.load(request),5)
            if (not isinstance(ctx,dict) or ctx.get("transfer_authorized") is not True
                    or ctx.get("request")!=request or ctx.get("parent_sid")!=sid
                    or ctx.get("digest")!=route["digest"] or ctx.get("sequence")!=2
                    or ctx.get("settings",{}).get("enabled") is not True
                    or "human_requested" not in ctx["settings"]["triggers"]
                    or len(ctx.get("indices",()))!=1 or ctx.get("leg_limit")!=1):
                raise Denied("Exact independently approved single-leg context required")
            state["context"]=ctx
            assets=await asyncio.wait_for(self.assets(ctx),5)
            if stop():raise Denied("Stopped")
            await ws.send_json({"event":"clear","streamSid":stream})
            for key in ("announcement","hold"):
                raw,digest=assets[key]
                frames=hold_frames(raw,digest)
                await play(ws,stream,frames,stop,timeout=25)
                if stop():raise Denied("Stopped")
            await asyncio.to_thread(append_observation,self.ledger,request,sid,route["digest"],
                "human_requested","announcement_completed",1)
            await asyncio.to_thread(append_observation,self.ledger,request,sid,route["digest"],
                "human_requested","ringing",2,1)
            async def exact():
                fresh=await asyncio.wait_for(self.load(request),5)
                if fresh!=ctx or stop():raise Denied("Transfer permission changed")
                if math.floor(deadline-asyncio.get_running_loop().time())<ctx["remaining_seconds"]:
                    raise Denied("Original deadline insufficient")
                return {**ctx,"bridge_ready":True,"handlers_ready":True}
            # Handler readiness remains an explicit separately approved
            # context requirement, not inferred from an HTTP response.
            if ctx.get("handlers_ready") is not True:raise Denied("Signed handlers not accepted")
            result=await self.carrier.redirect_transfer(exact)
            if result.get("submitted") is not True:raise Denied("Redirect uncertain")
            while not stop():
                event=await asyncio.wait_for(ws.receive_json(),min(8,max(.01,deadline-asyncio.get_running_loop().time())))
                if not isinstance(event,dict) or event.get("streamSid")!=stream:raise Denied("Stream mismatch")
                if event.get("event")=="stop":
                    state["confirmed"]=True
                    return True
                if event.get("event")=="dtmf" and event.get("dtmf",{}).get("digit")=="0":
                    raise Denied("Caller stopped")
            raise Denied("Stopped")
        finally:
            if not state["confirmed"]:
                state["released"].set()
                self.sessions.pop(request,None)
    async def resume(self,ctx,outcome):
        """Signed result service calls only after independently verified failure."""
        from abenext_engage.live_call_flow import hangup
        request=ctx["request"]
        state=self.sessions.get(request)
        if state is None:return hangup()
        try:
            await asyncio.wait_for(state["released"].wait(),5)
            if outcome not in ("busy","no_answer","failed") or not state["confirmed"] or state["stop"]():return hangup()
            current=await asyncio.wait_for(self.evidence(ctx),5)
            if (not isinstance(current,dict) or current.get("parent_present") is not True
                    or current.get("fresh_authorization") is not True or current.get("bridge_released") is not True):
                return hangup()
            seconds=math.floor(state["deadline"]-asyncio.get_running_loop().time())
            if seconds<1 or state["stop"]():return hangup()
            return await asyncio.to_thread(issue_resume,self.ledger,request,ctx["parent_sid"],ctx["digest"],
                current["settings"],ctx["public_origin"],evidence={
                    "old_relay_closed":True,"old_socket_released":True,"hold_stopped":True,
                    "bridge_released":True,"parent_present":True,"fresh_authorization":True,
                    "remaining_seconds":seconds,"stopped":False})
        finally:
            self.sessions.pop(request,None)
    async def current_context(self):
        """Resolve the sole active owner; never trust webhook destination input."""
        self.prune()
        if len(self.sessions)!=1:raise Denied("Single active transfer owner required")
        request,state=next(iter(self.sessions.items()))
        if state["stop"]() or "context" not in state:raise Denied("Transfer unavailable")
        current=await asyncio.wait_for(self.load(request),5)
        if current!=state["context"]:raise Denied("Transfer context changed")
        return current

    def release_socket(self,request):
        state=self.sessions.get(request)
        if state and state["confirmed"]:state["released"].set()

    def discard(self,request):
        state=self.sessions.pop(request,None)
        if state:state["released"].set()

    def prune(self):
        now=asyncio.get_running_loop().time()
        for request,state in list(self.sessions.items()):
            if now>=state["deadline"] or state["stop"]():self.discard(request)
