import unittest
from abenext_engage.sip_local import LocalDialog,request,authorization,parse,signaling_test

class LocalSIPTests(unittest.TestCase):
    def test_actual_local_dialog(self):
        result=signaling_test()
        self.assertTrue(all(result[k] for k in ("registered","invite","ack","bye")))
        self.assertEqual(result["rtp_frames"],2)
        self.assertEqual(result["external_requests"],0)
    def test_registration_replay_and_wrong_password(self):
        d=LocalDialog(32000,32001,32002,"fictional-password")
        cid="a"*32
        first=request("REGISTER",32000,32001,cid,1,"b"*32)
        self.assertEqual(parse(d.handle(first))[0],"SIP/2.0 401 Unauthorized")
        with self.assertRaises(ValueError):d.handle(first)
        uri="sip:127.0.0.1:32001"
        wrong=authorization("wrong",d.nonce,uri,"c"*32)
        with self.assertRaises(ValueError):d.handle(request("REGISTER",32000,32001,cid,2,"d"*32,auth=wrong))
        self.assertEqual(d.stage,"challenged")
        good=authorization(d.password,d.nonce,uri,"c"*32)
        final=request("REGISTER",32000,32001,cid,2,"e"*32,auth=good)
        self.assertEqual(parse(d.handle(final))[0],"SIP/2.0 200 OK")
        with self.assertRaises(ValueError):d.handle(final)
        with self.assertRaises(ValueError):d.handle(request("BYE",32000,32001,cid,2,"f"*32,tag=d.tag))
    def test_malformed(self):
        raw=request("REGISTER",32000,32001,"a"*32,1,"b"*32)
        for bad in (raw+b"x",raw.replace(b"Content-Length: 0",b"Content-Length: 1"),raw.replace(b"Content-Length: 0",b"Content-Length: 0\r\ncontent-length: 0")):
            with self.assertRaises(ValueError):parse(bad)
