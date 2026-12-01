import unittest
from abenext_engage.install_policy import decision

class InstallPolicyTests(unittest.TestCase):
    def test_existing_key_never_replaced(self):
        self.assertEqual(decision("existing",True,12,True),"preserve")
    def test_clean_install(self):
        self.assertEqual(decision(None,False,0,False),"initialize")
    def test_recovery_refusal(self):
        for args in [(None,False,1,False),(None,False,0,True),(None,False,None,False),(None,False,False,False)]:
            self.assertEqual(decision(*args),"blocked_existing_data")
        self.assertEqual(decision(None,True,0,False),"blocked_invalid_key")
