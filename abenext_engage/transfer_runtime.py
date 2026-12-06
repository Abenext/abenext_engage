"""Opt-in live handoff between the existing AI relay, carrier and Dial action.

The factory caller supplies independently approved contexts and assets.
No default production registration, grant, contact resolver or secret.
Explicit DTMF 9 is the implemented trigger; model-based transfer evaluation
is not enabled. Non-retaining calls only; one approved group per handoff.
"""
import asyncio
import hashlib
import math
import time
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
        state={"released":asyncio.Event(),"deadline":deadline,"stop":stop,"confirmed":False,
               "retention_days":route.get("settings",{}).get("retention_days",1)}
        self.sessions[request]=state
        try:
            ctx=await asyncio.wait_for(self.load(request),5)
            if (not isinstance(ctx,dict) or ctx.get("transfer_authorized") is not True
                    or ctx.get("request")!=request or ctx.get("parent_sid")!=sid
                    or ctx.get("digest")!=route["digest"] or ctx.get("sequence")!=2
                    or ctx.get("settings",{}).get("enabled") is not True
                    or "human_requested" not in ctx["settings"]["triggers"]
                    or not isinstance(ctx.get("indices"),tuple)
                    or type(ctx.get("leg_limit")) is not int
                    or not 1<=len(ctx["indices"])<=ctx["leg_limit"]<=10
                    or (len(ctx["indices"])>1 and ctx["settings"].get("strategy")!="simultaneous")):
                raise Denied("Exact independently approved transfer group required")
            state["context"]=ctx
            assets=await asyncio.wait_for(self.assets(ctx),5)
            if stop():raise Denied("Stopped")
            await ws.send_json({"event":"clear","streamSid":stream})
            for key in ("announcement","hold"):
                raw,digest=assets[key]
                frames=hold_frames(raw,digest)
                if await play(ws,stream,frames,stop,timeout=25) is not True or stop():
                    raise Denied("Approved playback not confirmed")
            await asyncio.to_thread(append_observation,self.ledger,request,sid,route["digest"],
                "human_requested","announcement_completed",1)
            await asyncio.to_thread(append_observation,self.ledger,request,sid,route["digest"],
                "human_requested","ringing",2,len(ctx["indices"]))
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
        rotated=False
        try:
            await asyncio.wait_for(state["released"].wait(),5)
            if outcome not in ("busy","no_answer","failed") or not state["confirmed"] or state["stop"]():return hangup()
            current=await asyncio.wait_for(self.evidence(ctx),5)
            if (not isinstance(current,dict) or current.get("parent_present") is not True
                    or current.get("fresh_authorization") is not True or current.get("bridge_released") is not True):
                return hangup()
            seconds=math.floor(state["deadline"]-asyncio.get_running_loop().time())
            if seconds<1 or state["stop"]():return hangup()
            response=await asyncio.to_thread(issue_resume,self.ledger,request,ctx["parent_sid"],ctx["digest"],
                current["settings"],ctx["public_origin"],evidence={
                    "old_relay_closed":True,"old_socket_released":True,"hold_stopped":True,
                    "bridge_released":True,"parent_present":True,"fresh_authorization":True,
                    "remaining_seconds":seconds,"stopped":False})
            rotated=True
            return response
        finally:
            self.sessions.pop(request,None)
            # If no fresh ticket was issued, close the original non-retaining
            # media reservation only after confirmed socket release. Carrier
            # reconciliation still independently establishes terminal status.
            if not rotated and state["confirmed"] and state["released"].is_set():
                try:
                    await asyncio.to_thread(self.ledger.close_media,request,
                        time.time()+state["retention_days"]*86400,None,None,None,False,
                        {"transfer_result":outcome,"relay_completed":False})
                except Exception:pass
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
