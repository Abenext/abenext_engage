"""Explicitly injected callback scheduler. No default resolver or activation."""
import asyncio
from abenext_engage.transfer_history import due_callback_reviews
from abenext_engage.transfer_callback_dispatch import dispatch_due
from abenext_engage.live_call_ledger import Denied

class CallbackScheduler:
    def __init__(self,ledger,resolve,flow,carrier,stop_check):
        self.ledger=ledger;self.resolve=resolve;self.flow=flow;self.carrier=carrier;self.stop=stop_check
        self.lock=asyncio.Lock()
    async def tick(self):
        """At most one due job per tick; no retry after durable claim."""
        if self.stop() or self.lock.locked():return False
        async with self.lock:
            if self.stop():return False
            active=await asyncio.to_thread(self.ledger.active_calls)
            if active:return False
            due=await asyncio.to_thread(due_callback_reviews,self.ledger)
            if not due or self.stop():return False
            async def resolve(request):
                if self.stop():raise PermissionError("Scheduler stopped")
                ctx=await self.resolve(request)
                if self.stop():raise PermissionError("Scheduler stopped")
                return ctx
            # Denied jobs should not starve the rest of the queue.
            for job in due[:5]:
                if self.stop():return False
                try:result=await dispatch_due(self.ledger,job["request"],resolve,self.flow,self.carrier)
                except (Denied,PermissionError):continue
                # Stop on any claimed/uncertain result.
                return result.get("submitted") is True
            return False
