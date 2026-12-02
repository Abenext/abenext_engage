import ssl
import unittest
from abenext_engage.testing_matrix import milestones
from abenext_engage.e6_policy import ROUTES
from abenext_engage.http_smoke import run
from abenext_engage.sip_tls import approved_target,probe

class TestingRelease(unittest.TestCase):
    def test_inventory(self):
        rows=milestones()
        self.assertEqual([r["number"] for r in rows],list(range(1,13)))
        self.assertTrue(all(not r["accepted"] for r in rows))
        self.assertTrue(all(r["route"] in dict(ROUTES) for r in rows))
    def test_real_loopback_http(self):
        self.assertEqual(run(),{"channels":4,"widget":True,"replay":True,"invalid_auth_rejected":True,"external_dispatches":0})
    def test_tls_approval_and_fail_closed(self):
        name="abcdefghij"
        row={"method":"SIP Trunk","transport":"TLS","host":"sip.example.test","port":5061}
        item={"host":"sip.example.test","port":5061,"ip":"8.8.8.8"}
        self.assertEqual(approved_target(name,row,{name:item}),("sip.example.test",5061,"8.8.8.8"))
        for ip in ("127.0.0.1","10.0.0.1","169.254.169.254","224.0.0.1","::1","192.0.2.1"):
            with self.assertRaises(ValueError):approved_target(name,row,{name:{**item,"ip":ip}})
        with self.assertRaises(ValueError):approved_target(name,row,{name:{**item,"port":5062}})
        with self.assertRaises(ValueError):approved_target(name,row,{})
        def fake(address,timeout):
            self.assertEqual(address,("8.8.8.8",5061))
            self.assertEqual(timeout,5)
            raise OSError("fictional failure")
        self.assertFalse(probe(approved_target(name,row,{name:item}),connector=fake)["verified"])
        ctx=ssl._create_unverified_context()
        with self.assertRaises(ValueError):probe(approved_target(name,row,{name:item}),connector=fake,context=ctx)
