import unittest
from abenext_engage.chat_channel_policy import CHANNELS,validate,public,conversation_key

BASE={"label":"Fictional","agent":"abcdefghij","source":"1234567890","account":"","token":"","secret":"","verify_token":""}
class ChannelPolicyTests(unittest.TestCase):
    def test_website_and_meta(self):
        self.assertEqual(len(CHANNELS),5)
        self.assertEqual(validate("website",BASE)["channel"],"website")
        for channel in ("whatsapp","messenger","instagram"):
            profile={**BASE,"account":"123","token":"dummy-access","secret":"dummy-secret","verify_token":"dummy-verify"}
            saved=validate(channel,profile)
            self.assertNotIn("token",public(saved))
            self.assertEqual(validate(channel,{**BASE,"account":"123"},saved)["token"],"dummy-access")
            with self.assertRaises(ValueError):validate(channel,{**BASE,"account":"456"},saved)
    def test_telegram(self):
        profile={**BASE,"account":"123","token":"123:"+"a"*25,"secret":"test_secret"}
        self.assertEqual(validate("telegram",profile)["account"],"123")
        with self.assertRaises(ValueError):validate("telegram",{**profile,"account":"456"})
    def test_isolation(self):
        key=b"x"*32
        a=conversation_key(key,"whatsapp","123","peer-1")
        for other in (conversation_key(key,"telegram","123","peer-1"),conversation_key(key,"whatsapp","456","peer-1"),conversation_key(key,"whatsapp","123","peer-2"),conversation_key(b"y"*32,"whatsapp","123","peer-1")):
            self.assertNotEqual(a,other)
        self.assertEqual(a,conversation_key(key,"whatsapp","123","peer-1"))
        self.assertNotIn("peer",a)
