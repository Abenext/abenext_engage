import unittest
from abenext_engage.transfer_coordinator import coordinate
from abenext_engage.transfer_draft_policy import defaults

SETTINGS={**defaults(),"enabled":True,"ring_timeout":10,"destinations":[
    {"kind":"mobile","label":"Support","destination":"+12025550101"},
    {"kind":"3cx","label":"Desk","destination":"desk-101"},
    {"kind":"sip","label":"Queue","destination":"queue-2"}]}

class Fixture:
    """Synthetic adapter only; no real sockets, provider calls or entitlement."""
    def __init__(self,outcomes=(),deny=None):
        self.outcomes=iter(outcomes)
        self.deny=deny
        self.trace=[]
        self.stop=False
    def stopped(self):return self.stop
    async def step(self,name,*args):
        self.trace.append((name,*args))
        return self.deny!=name
    async def authorize(self):return await self.step("authorize")
    async def pause_ai(self):return await self.step("pause")
    async def announce(self,reason):return await self.step("announce",reason)
    async def start_hold(self):return await self.step("hold")
    async def stop_hold(self):return await self.step("hold_end")
    async def release(self):return await self.step("release")
    async def resume_ai(self):return await self.step("resume")
    async def quarantine(self):return await self.step("quarantine")
    async def record(self,event,group_size):return await self.step("record",event,group_size)
    async def attempt(self,indices):
        await self.step("attempt",indices)
        return next(self.outcomes)

class CoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def run_case(self,a,settings=SETTINGS,**kw):
        return await coordinate(a,settings,"human_requested",
            **{"remaining_seconds":90,"leg_limit":3,**kw})
    async def test_busy_then_human(self):
        a=Fixture(("busy","human_confirmed"))
        result=await self.run_case(a)
        self.assertEqual(result,{"status":"human_confirmed","attempt_count":2})
        trace=a.trace
        self.assertLess(trace.index(("announce","human_requested")),trace.index(("hold",)))
        self.assertLess(trace.index(("record","ringing",1)),trace.index(("attempt",(0,))))
        self.assertIn(("attempt",(1,)),trace)
        self.assertNotIn(("resume",),trace)
    async def test_all_fail_resume(self):
        a=Fixture(("busy","no_answer","failed"))
        result=await self.run_case(a)
        self.assertEqual(result["status"],"ai_resumed")
        self.assertEqual(result["attempt_count"],3)
        self.assertTrue(result["callback_offer"])
        self.assertLess(a.trace.index(("release",)),a.trace.index(("resume",)))
    async def test_parallel_budget_and_round_robin(self):
        a=Fixture(("human_confirmed",))
        result=await self.run_case(a,{**SETTINGS,"strategy":"simultaneous"})
        self.assertEqual(result["attempt_count"],3)
        self.assertIn(("attempt",(0,1,2)),a.trace)
        b=Fixture()
        result=await self.run_case(b,{**SETTINGS,"strategy":"simultaneous"},leg_limit=2)
        self.assertEqual(result["status"],"not_started")
        self.assertNotIn(("pause",),b.trace)
        c=Fixture(("human_confirmed",))
        await self.run_case(c,{**SETTINGS,"strategy":"round_robin"},round_robin_index=2)
        self.assertIn(("attempt",(2,)),c.trace)
    async def test_uncertainty_no_retry_no_resume(self):
        a=Fixture(("uncertain",))
        self.assertEqual((await self.run_case(a))["status"],"uncertain")
        self.assertEqual(len([x for x in a.trace if x[0]=="attempt"]),1)
        self.assertIn(("quarantine",),a.trace)
        self.assertNotIn(("resume",),a.trace)
    async def test_failed_prerequisites(self):
        for deny in ("authorize","announce","hold","record"):
            a=Fixture(deny=deny)
            result=await self.run_case(a)
            self.assertIn(result["status"],("uncertain","not_started"))
            self.assertFalse(any(x[0]=="attempt" for x in a.trace))
        a=Fixture(("busy",),deny="release")
        self.assertEqual((await self.run_case(a,leg_limit=1))["status"],"uncertain")
        self.assertNotIn(("resume",),a.trace)
    async def test_stop(self):
        a=Fixture()
        a.stop=True
        self.assertEqual((await self.run_case(a))["status"],"not_started")
        self.assertFalse(a.trace)

    async def test_revoked_after_ringing_reservation_never_dispatches(self):
        class Revoked(Fixture):
            async def record(self,event,group_size):
                result=await super().record(event,group_size)
                if event=="ringing":
                    self.deny="authorize"
                return result
        a=Revoked(("human_confirmed",))
        result=await self.run_case(a)
        self.assertEqual(result["status"],"uncertain")
        self.assertIn(("record","ringing",1),a.trace)
        self.assertFalse(any(x[0]=="attempt" for x in a.trace))
        self.assertIn(("quarantine",),a.trace)
        self.assertNotIn(("resume",),a.trace)
