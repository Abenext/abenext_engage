import struct
import unittest
from abenext_engage.rtp_media import Packet,parse,Playout,decode_sample,decode_pcm,encode_pcm,self_test,SAMPLES

class RTPMediaTests(unittest.TestCase):
    def test_known_decode_vectors(self):
        self.assertEqual([decode_sample(x,0) for x in (255,127,0,128)],[0,0,-32124,32124])
        self.assertEqual([decode_sample(x,8) for x in (213,85,170,42)],[8,-8,32256,-32256])
        for pt in (0,8):
            raw=struct.pack("<160h",*([1000,-1000]*80))
            result=struct.unpack("<160h",decode_pcm(encode_pcm(raw,pt),pt))
            self.assertTrue(all(abs(a-b)<=64 for a,b in zip(result,struct.unpack("<160h",raw))))
    def test_header_and_wrap(self):
        p=Packet(0,65535,4294967295,123,bytes(SAMPLES),True)
        self.assertEqual(parse(p.wire()),p)
        self.assertEqual(p.wire()[:4],bytes([128,128,255,255]))
        for bad in (p.wire()[:-1],bytes([144])+p.wire()[1:],p.wire()[:1]+bytes([96])+p.wire()[2:]):
            with self.assertRaises(ValueError):parse(bad)
        self.assertEqual([x["codec"] for x in self_test()],["PCMU","PCMA"])
    def test_stream_conflicts(self):
        player=Playout(8,123,10,1000)
        def p(seq=10,stamp=1000,ssrc=123,data=bytes(SAMPLES)):
            return Packet(8,seq,stamp,ssrc,data).wire()
        self.assertEqual(player.push(p()),"queued")
        for raw in (p(ssrc=124),p(stamp=1001),p(seq=18,stamp=2280),p(data=bytes([1])*SAMPLES)):
            with self.assertRaises(ValueError):player.push(raw)
        self.assertEqual(player.pull(),decode_pcm(bytes(SAMPLES),8))
        self.assertEqual(player.pull(),bytes(320))
        self.assertEqual(player.push(p()),"late")
