import struct
import unittest
from abenext_engage.gemini_telephone_audio import TelephoneAudio,self_test
from abenext_engage.rtp_media import encode_pcm

class TelephoneAudioTest(unittest.TestCase):
    def test_local(self):
        self.assertTrue(self_test()["passed"])

    def test_split_invariance(self):
        data=encode_pcm(struct.pack("<160h",*range(-8000,8000,100)),0)*3
        a,b=TelephoneAudio(),TelephoneAudio()
        expected=a.ingress(data)
        actual=[]
        for i in range(0,len(data),37):
            actual.extend(b.ingress(data[i:i+37]))
        self.assertEqual(actual,expected)
        pcm=struct.pack("<480h",*range(-240,240))*3
        expected=a.egress(pcm)
        actual=[]
        for i in range(0,len(pcm),113):
            actual.extend(b.egress(pcm[i:i+113]))
        self.assertEqual(actual,expected)

    def test_padding_and_interrupt(self):
        a=TelephoneAudio()
        self.assertEqual(a.egress(bytes(200)),[])
        self.assertEqual(len(a.finish_output()[0]),160)
        self.assertEqual(a.finish_output(),[])
        a.egress(bytes(200))
        a.interrupt_output()
        self.assertEqual(a.finish_output(),[])
        a.egress(b"x")
        with self.assertRaises(ValueError):
            a.finish_output()

    def test_limits(self):
        a=TelephoneAudio()
        for method in (a.ingress,a.egress):
            with self.assertRaises(ValueError):
                method(bytes(48001))
            with self.assertRaises(ValueError):
                method("invalid")
