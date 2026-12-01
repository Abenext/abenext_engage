import io
import json
import unittest
from unittest.mock import Mock
from abenext_engage.provider_test_policy import allowed,validate_credentials,account_read,NoRedirect

SID="AC"+"a"*32
TOKEN="b"*32


class Response(io.BytesIO):
    status=200


class ProviderTestPolicyTests(unittest.TestCase):
    def test_gate(self):
        args=["test.local",["frappe","abenext_engage"],"Administrator",1,0]
        self.assertTrue(allowed(*args))
        for index,value in ((0,"abenext.com"),(1,["frappe","erpnext","abenext_engage"]),(2,"Guest"),(3,True),(3,"1"),(4,1)):
            changed=list(args);changed[index]=value
            self.assertFalse(allowed(*changed))

    def test_read_fixed_destination_no_secret_return(self):
        opener=Mock()
        opener.open.return_value=Response(json.dumps({"sid":SID,"status":"active","auth_token":TOKEN}).encode())
        result=account_read(SID,TOKEN,opener)
        request=opener.open.call_args.args[0]
        self.assertEqual(request.get_method(),"GET")
        self.assertEqual(request.full_url,"https://api.twilio.com/2010-04-01/Accounts/"+SID+".json")
        self.assertEqual(result["state"],"Account access verified")
        self.assertNotIn(TOKEN,str(result))
        self.assertNotIn(SID,str(result))
        self.assertEqual(opener.open.call_args.kwargs["timeout"],10)

    def test_inactive_mismatch_large_body(self):
        for value in (json.dumps({"sid":SID,"status":"closed"}).encode(),json.dumps({"sid":"wrong","status":"active"}).encode(),b"x"*65537,b"not json"):
            opener=Mock()
            opener.open.return_value=Response(value)
            self.assertEqual(account_read(SID,TOKEN,opener)["state"],"Unverified")

    def test_invalid_format_and_redirect(self):
        for sid,token in (("https://example.invalid",TOKEN),(SID,"bad\nheader")):
            with self.assertRaises(ValueError):
                validate_credentials(sid,token)
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,"",{},"https://other.invalid"))
