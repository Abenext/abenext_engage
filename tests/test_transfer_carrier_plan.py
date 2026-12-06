import unittest
from xml.etree.ElementTree import fromstring
from abenext_engage.transfer_draft_policy import defaults
from abenext_engage.transfer_carrier_plan import mapping_digest,dial_plan,reconcile_group,resume_permitted

CFG={**defaults(),"enabled":True,"strategy":"simultaneous","ring_timeout":10,"destinations":[
    {"kind":"mobile","label":"Mobile","destination":"+12025550101"},
    {"kind":"landline","label":"Office","destination":"+12025550102"},
    {"kind":"3cx","label":"Desk","destination":"desk-1"}]}
MAP={"desk-1":"sip:desk@example.invalid;transport=tls"}
P="CA"+"a"*32
A="AC"+"b"*32
C=["CA"+x*32 for x in "cde"]

class PlanTests(unittest.TestCase):
    def plan(self,**kwargs):
        return dial_plan(CFG,MAP,mapping_digest(CFG,MAP),(0,1,2),
            **{"public_origin":"https://example.invalid","caller_id":"+12025550103",
               "remaining_seconds":60,"leg_limit":3,**kwargs})
    def test_phone_and_sip_twiml(self):
        result=self.plan()
        d=fromstring(result["twiml"]).find("Dial")
        self.assertEqual([n.tag for n in d],["Number","Number","Sip"])
        self.assertEqual(d.get("timeLimit"),"45")
        self.assertEqual(d.get("record"),"do-not-record")
        self.assertTrue(all(n.get("url").endswith("/transfer-screen") for n in d))
        self.assertEqual(result["targets"][-1],MAP["desk-1"])
    def test_fail_closed(self):
        with self.assertRaises(ValueError):self.plan(leg_limit=2)
        with self.assertRaises(ValueError):self.plan(remaining_seconds=15)
        with self.assertRaises(ValueError):self.plan(caller_id="+12025550101")
        with self.assertRaises(ValueError):mapping_digest(CFG,{"desk-1":"sip:desk@example.invalid?header=x"})
        with self.assertRaises(ValueError):dial_plan(CFG,MAP,"0"*64,(0,1,2),
            public_origin="https://example.invalid",caller_id="+12025550103",remaining_seconds=60,leg_limit=3)
    def test_reconcile_and_resume(self):
        targets=self.plan()["targets"]
        rows=[{"sid":sid,"parent_call_sid":P,"account_sid":A,"direction":"outbound-dial","to":t,"status":"busy"} for sid,t in zip(C,targets)]
        self.assertEqual(reconcile_group(P,A,targets,rows),"busy")
        rows[0]["status"]="in-progress"
        self.assertEqual(reconcile_group(P,A,targets,rows),"uncertain")
        self.assertEqual(reconcile_group(P,A,targets,rows,accepted_sid=C[0],bridge_sid=C[0]),"human_confirmed")
        self.assertEqual(reconcile_group(P,A,targets,rows,accepted_sid=C[0],bridge_sid=C[1]),"uncertain")
        rows[1]["parent_call_sid"]="CA"+"f"*32
        self.assertEqual(reconcile_group(P,A,targets,rows,accepted_sid=C[0],bridge_sid=C[0]),"uncertain")
        flags=dict(group_outcome="busy",bridge_released=True,hold_stopped=True,parent_present=True,fresh_authorization=True,remaining_seconds=10,stopped=False)
        self.assertTrue(resume_permitted(**flags))
        for k in ("bridge_released","hold_stopped","parent_present","fresh_authorization"):
            self.assertFalse(resume_permitted(**{**flags,k:False}))
        self.assertFalse(resume_permitted(**{**flags,"group_outcome":"uncertain"}))
