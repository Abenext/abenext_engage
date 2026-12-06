"""Internal handover orchestration; deliberately no production adapter or entrypoint.

An adapter must own the existing authenticated parent call, implement the
separate approved transfer entitlement, and independently verify all media
and carrier observations. No route, credential, grant, or consent is created
here. Never expose this coordinator as a whitelisted method.
"""
import asyncio
import math
from abenext_engage.transfer_draft_policy import validate
from abenext_engage.transfer_review_plan import preview_groups

FAILURES=("busy","no_answer","failed")
OUTCOMES=FAILURES+("human_confirmed","uncertain")

class TransferUnavailable(Exception):
    pass

async def coordinate(adapter,settings,reason,*,remaining_seconds,leg_limit,round_robin_index=0):
    """Coordinate one transfer under a trusted, separately authorized adapter.

    Required async adapter contract:
      authorize(): revalidate exact parent, configuration, signed transfer
        entitlement, remaining budget, participant permissions and stop state.
      pause_ai(): relinquish AI audio ownership; no recording during handover
        except under the already applicable consent and approved design.
      announce(reason): acknowledge exact approved announcement playback.
      start_hold(): confirm approved hold asset playback/ownership.
      attempt(indices): use only approved mapped destination indices; return
        a reconciled group result, not a ringing or merely answered status.
        For failure, all child legs must be conclusively terminal.
      stop_hold(): confirm hold media stopped; no pending playback.
      release(): confirm bridge released, caller still present and no child
        can subsequently connect. Does not create/reuse a media ticket.
      resume_ai(): fresh authorized AI session ownership.
      record(event,group_size): persist a verified observation; True only
        for a new append, not a replay.
      quarantine(): prevent automated retry/resume after uncertain ownership.
    stopped() is a synchronous trusted local stop check. No default adapter
    exists. No model or caller text may supply destination addresses.
    """
    cfg=validate(settings)
    if (not cfg["enabled"] or reason not in cfg["triggers"]
            or type(remaining_seconds) is not int or not 1<=remaining_seconds<=90
            or type(leg_limit) is not int or not 1<=leg_limit<=10
            or type(round_robin_index) is not int or round_robin_index<0):
        raise TransferUnavailable("Transfer configuration unavailable")
    loop=asyncio.get_running_loop()
    deadline=loop.time()+remaining_seconds
    touched=False
    legs=0
    def left():
        return max(0,math.floor(deadline-loop.time()))
    def check():
        if adapter.stopped() or loop.time()>=deadline:
            raise TransferUnavailable("Stopped or parent deadline reached")
    async def bounded(method,*args,limit=5):
        check()
        async def monitor():
            while True:
                check()
                await asyncio.sleep(.1)
        work=asyncio.create_task(method(*args))
        guard=asyncio.create_task(monitor())
        try:
            async with asyncio.timeout(min(limit,deadline-loop.time())):
                done,_=await asyncio.wait((work,guard),return_when=asyncio.FIRST_COMPLETED)
                if guard in done:
                    await guard
                result=await work
                check()
                return result
        finally:
            for task in (work,guard):
                if not task.done():task.cancel()
            await asyncio.gather(work,guard,return_exceptions=True)
    async def checked(method,*args,limit=5):
        if await bounded(method,*args,limit=limit) is not True:
            raise TransferUnavailable("Required confirmation absent")
    async def auth():
        await checked(adapter.authorize)
    async def record(event,size=0):
        await checked(adapter.record,event,size)
    async def quarantine():
        # Cleanup is not authorization to dispatch or resume. Even if it
        # fails, the result must remain uncertain; external reconciliation
        # of the original durable reservation is required.
        try:
            await asyncio.wait_for(adapter.quarantine(),2)
        except Exception:
            pass
    try:
        await auth()
        groups=preview_groups(cfg,round_robin_index=round_robin_index,
            remaining_seconds=left(),leg_limit=leg_limit)
        if not groups:
            return {"status":"not_started","attempt_count":0}
        touched=True
        await checked(adapter.pause_ai)
        await auth()
        await checked(adapter.announce,reason,limit=25)
        await record("announcement_completed")
        for group in groups:
            await auth()
            if left()<cfg["ring_timeout"]+5 or legs+len(group)>leg_limit:
                break
            await checked(adapter.start_hold)
            await auth()
            if left()<cfg["ring_timeout"]+5:
                await checked(adapter.stop_hold)
                break
            # A durable event precedes dispatch: a retry must not treat an
            # earlier unresolved reservation as a new attempt.
            await record("ringing",len(group))
            # Reservation itself can outlive the authorization or consume
            # the remaining ring window. Never dispatch against that stale
            # snapshot. An unresolved reservation is quarantined, not retried.
            legs+=len(group)
            await auth()
            if left()<cfg["ring_timeout"]+5:
                raise TransferUnavailable("Reserved leg no longer fits parent deadline")
            outcome=await bounded(adapter.attempt,group,limit=cfg["ring_timeout"]+5)
            if outcome not in OUTCOMES or outcome=="uncertain":
                raise TransferUnavailable("Carrier outcome unconfirmed")
            await checked(adapter.stop_hold)
            await record(outcome)
            if outcome=="human_confirmed":
                return {"status":"human_confirmed","attempt_count":legs}
        await auth()
        await checked(adapter.release)
        await record("unavailable")
        await auth()
        await checked(adapter.resume_ai)
        return {"status":"ai_resumed","attempt_count":legs,"callback_offer":True}
    except asyncio.CancelledError:
        if touched:await quarantine()
        raise
    except Exception:
        if touched:
            await quarantine()
            return {"status":"uncertain","attempt_count":legs}
        return {"status":"not_started","attempt_count":0}
