import tempfile
import unittest
from pathlib import Path
from abenext_engage.telephone_test_job_policy import root,exclusive,available,verify
class JobTests(unittest.TestCase):
    def test_exact_expiring_approval(self):
        plan={"number":"+12025550102","direction":"outgoing"}
        a={"agent":"a","plan":plan,"fingerprint":"f","expires":100}
        self.assertTrue(verify(a,"a",plan,"f",now=99))
        for changed in ({**plan,"direction":"incoming"},{**plan,"number":"+12025550103"}):
            with self.assertRaises(PermissionError):verify(a,"a",changed,"f",now=99)
        with self.assertRaises(PermissionError):verify(a,"a",plan,"f",now=100)
    def test_one_reservation_and_stop(self):
        with tempfile.TemporaryDirectory() as d:
            p=root(Path(d),True)
            self.assertTrue(available(p))
            exclusive(p/"job.reserved",{"id":1})
            self.assertFalse(available(p))
            with self.assertRaises(FileExistsError):exclusive(p/"job.reserved",{"id":2})
