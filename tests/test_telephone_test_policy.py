import unittest
from abenext_engage.telephone_test_policy import validate,check_request

class TelephoneTestPlanTests(unittest.TestCase):
    def setUp(self):
        self.plan={"number":"+12025550102","direction":"outgoing","seconds":60,"greeting":True,
                   "recording":False,"transcript":False,"summary":False,"artifact_consent":False}
    def test_bounded_plan(self):
        self.assertEqual(validate(self.plan,"+12025550101"),self.plan)
        for change in ({"seconds":61},{"seconds":True},{"number":"+12025550101"},{"number":"03001234567"},{"direction":"both"},{"recording":True},{"summary":True},{"transcript":"true"}):
            with self.assertRaises(ValueError):validate({**self.plan,**change},"+12025550101")
    def test_artifact_consent(self):
        self.assertTrue(validate({**self.plan,"recording":True,"artifact_consent":True},"+12025550101")["recording"])
    def test_confirmation(self):
        with self.assertRaises(PermissionError):check_request("invalid","wrong",True,True)
        with self.assertRaises(PermissionError):check_request("invalid","CHECK_TELEPHONE_TEST_READINESS",False,True)
