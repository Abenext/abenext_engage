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
from abenext_engage.transfer_child_screen import claim_plan
from abenext_engage.transfer_carrier_plan import dial_plan

class TransferRuntime:
    def __init__(self,ledger,carrier,load_context,load_assets,load_resume_evidence):
        self.ledger=ledger;self.carrier=carrier;self.load=load_context
        self.assets=load_assets;self.evidence=load_resume_evidence
        self.sessions={}
    async def handoff(self,ws,request,sid,stream,route,deadline,stop,*,reason="human_requested"):
        """Exclusive old socket owner after relay shutdown.

        Keep socket open until provider stop after REST redirect, rather than
        locally closing Connect/Stream before submitting Dial. A stop event
        is only stream release evidence, not proof the caller is still present.
        """
        self.prune()
        if self.sessions or stop():raise Denied("Transfer already owned or stopped")
        state={"released":asyncio.Event(),"deadline":deadline,"stop":stop,"confirmed":False,
               "retention_days":route.get("settings",{}).get("retention_days",1),
               "retaining":any(route.get("settings",{}).get(k) for k in ("recording","transcript","automatic_summary"))}
        self.sessions[request]=state
        try:
            ctx=await asyncio.wait_for(self.load(request),5)
            if (not isinstance(ctx,dict) or ctx.get("transfer_authorized") is not True
                    or ctx.get("request")!=request or ctx.get("parent_sid")!=sid
                    or ctx.get("digest")!=route["digest"] or ctx.get("sequence")!=2
                    or ctx.get("settings",{}).get("enabled") is not True
                    or reason not in ("human_requested","unrecognized","no_answer","complex_query")
                    or reason not in ctx["settings"]["triggers"]
                    or not isinstance(ctx.get("indices"),tuple)
                    or type(ctx.get("leg_limit")) is not int
                    or not 1<=len(ctx["indices"])<=ctx["leg_limit"]<=10
                    or (len(ctx["indices"])>1 and ctx["settings"].get("strategy")!="simultaneous")):
                raise Denied("Exact independently approved transfer group required")
            if state["retaining"] and ctx.get("ai_segments_only") is not True:
                raise Denied("Separate AI-only recording handoff approval required")
            state["reason"]=reason
            state["context"]=ctx
            state["original_context"]=ctx
            state["attempted_indices"]=set(ctx["indices"])
            state["attempted_targets"]=set()
            assets=await asyncio.wait_for(self.assets(ctx),5)
            if stop():raise Denied("Stopped")
            await ws.send_json({"event":"clear","streamSid":stream})
            announcement="announcement" if reason=="human_requested" else "announcement_"+reason
            for key in (announcement,"hold"):
                raw,digest=assets[key]
                frames=hold_frames(raw,digest)
                if await play(ws,stream,frames,stop,timeout=25) is not True or stop():
                    raise Denied("Approved playback not confirmed")
            await asyncio.to_thread(append_observation,self.ledger,request,sid,route["digest"],
                reason,"announcement_completed",1)
            await asyncio.to_thread(append_observation,self.ledger,request,sid,route["digest"],
                reason,"ringing",2,len(ctx["indices"]))
            async def exact():
                fresh=await asyncio.wait_for(self.load(request),5)
                if fresh!=ctx or stop():raise Denied("Transfer permission changed")
                if math.floor(deadline-asyncio.get_running_loop().time())<ctx["remaining_seconds"]:
                    raise Denied("Original deadline insufficient")
                return {**ctx,"bridge_ready":True,"handlers_ready":True}
            # Handler readiness remains an explicit separately approved
            # context requirement, not inferred from an HTTP response.
            if ctx.get("handlers_ready") is not True:raise Denied("Signed handlers not accepted")
            if ctx.get("sequential_retry") is True:
                state["attempted_targets"].update(self._plan(ctx)["targets"])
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
        continued=False
        try:
            await asyncio.wait_for(state["released"].wait(),5)
            if outcome not in ("busy","no_answer","failed") or not state["confirmed"] or state["stop"]():return hangup()
            current=await asyncio.wait_for(self.evidence(ctx),5)
            if (not isinstance(current,dict) or current.get("parent_present") is not True
                    or current.get("fresh_authorization") is not True or current.get("bridge_released") is not True):
                return hangup()
            seconds=math.floor(state["deadline"]-asyncio.get_running_loop().time())
            if seconds<1 or state["stop"]():return hangup()
            next_twiml=await self.next_group(ctx,state,seconds)
            if next_twiml is not None:
                continued=True
                return next_twiml
            response=await asyncio.to_thread(issue_resume,self.ledger,request,ctx["parent_sid"],ctx["digest"],
                current["settings"],ctx["public_origin"],evidence={
                    "old_relay_closed":True,"old_socket_released":True,"hold_stopped":True,
                    "bridge_released":True,"parent_present":True,"fresh_authorization":True,
                    "remaining_seconds":seconds,"stopped":False,
                    "ai_segments_only":ctx.get("ai_segments_only") is True and current.get("ai_segments_only") is True})
            rotated=True
            return response
        finally:
            if not continued:self.sessions.pop(request,None)
            # If no fresh ticket was issued, close the original non-retaining
            # media reservation only after confirmed socket release. Carrier
            # reconciliation still independently establishes terminal status.
            if not continued and not rotated and state["confirmed"] and state["released"].is_set():
                try:
                    await asyncio.to_thread(self.ledger.close_media,request,
                        time.time()+state["retention_days"]*86400,None,None,None,False,
                        {"transfer_result":outcome,"relay_completed":False})
                except Exception:pass
    def _plan(self,ctx):
        return dial_plan(ctx["settings"],ctx["mapping"],ctx["mapping_digest"],ctx["indices"],
            public_origin=ctx["public_origin"],caller_id=ctx["calling_number"],
            remaining_seconds=ctx["remaining_seconds"],leg_limit=ctx["leg_limit"])

    async def next_group(self,ctx,state,seconds):
        """Return a new one-use Dial action only after a verified failed group.

        The original approved context must explicitly permit sequential retry.
        No additional REST redirect; the signed Dial action owns continuation.
        A failed reservation or claim is not retried or treated as success.
        """
        original=state.get("original_context",ctx)
        if original.get("sequential_retry") is not True:return None
        cfg=original["settings"]
        if cfg["strategy"] not in ("sequential","round_robin"):return None
        used=state["attempted_indices"]
        count=len(cfg["destinations"])
        if len(used)>=min(original["leg_limit"],count) or ctx["sequence"]+2>22:return None
        index=(ctx["indices"][-1]+1)%count
        if index in used or (cfg["strategy"]=="sequential" and index<=ctx["indices"][-1]):return None
        if seconds<cfg["ring_timeout"]+9:return None
        candidate={**original,"indices":(index,),"sequence":ctx["sequence"]+2,
            "remaining_seconds":min(seconds-2,original["remaining_seconds"])}
        if candidate["remaining_seconds"]<cfg["ring_timeout"]+6:return None
        plan=self._plan(candidate)
        if state["attempted_targets"].intersection(plan["targets"]):raise Denied("Duplicate transfer target")
        if (self.sessions.get(ctx["request"]) is not state or state["context"]!=ctx or state["stop"]()
                or await asyncio.wait_for(self.load(ctx["request"]),5)!=original):
            raise Denied("Original transfer authority changed")
        if state["stop"]() or math.floor(state["deadline"]-asyncio.get_running_loop().time())<candidate["remaining_seconds"]:
            return None
        recorded=await asyncio.to_thread(append_observation,self.ledger,ctx["request"],ctx["parent_sid"],ctx["digest"],
            state.get("reason","human_requested"),"ringing",candidate["sequence"],1)
        if recorded is not True:raise Denied("Next group already reserved")
        body=await asyncio.to_thread(claim_plan,self.ledger,candidate)
        if state["stop"]() or await asyncio.wait_for(self.load(ctx["request"]),5)!=original:
            raise Denied("Retry permission changed")
        if state["stop"]() or math.floor(state["deadline"]-asyncio.get_running_loop().time())<candidate["remaining_seconds"]:
            raise Denied("Retry deadline exhausted")
        state["context"]=candidate
        used.add(index)
        state["attempted_targets"].update(plan["targets"])
        return body

    async def current_context(self):
        """Resolve the sole active owner; never trust webhook destination input."""
        self.prune()
        if len(self.sessions)!=1:raise Denied("Single active transfer owner required")
        request,state=next(iter(self.sessions.items()))
        if state["stop"]() or "context" not in state:raise Denied("Transfer unavailable")
        current=await asyncio.wait_for(self.load(request),5)
        if current!=state.get("original_context",state["context"]):raise Denied("Transfer context changed")
        return state["context"]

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
