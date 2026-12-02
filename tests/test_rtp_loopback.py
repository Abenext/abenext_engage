import unittest
import time
from abenext_engage.rtp_loopback import describe,parse_description,answer,agreed,transport_test,local_socket,receive
from abenext_engage.rtp_media import Packet,Playout,SAMPLES

class LoopbackTests(unittest.TestCase):
    def test_negotiation(self):
        offer=describe(32000,(8,0),123)
        self.assertEqual(parse_description(offer).payloads,(8,0))
        response=answer(offer,32002,(0,),456)
        self.assertEqual(agreed(offer,response),0)
        with self.assertRaises(ValueError):answer(describe(32000,(8,),123),32002,(0,),456)
        with self.assertRaises(ValueError):agreed(describe(32000,(8,),123),response)
        with self.assertRaises(ValueError):agreed(offer,describe(32000,(8,),456))
    def test_reject_unsupported(self):
        offer=describe(32000,(0,8),123)
        for raw in (offer.replace("127.0.0.1","192.0.2.1"),offer.replace("RTP/AVP","RTP/SAVP"),offer.replace("PCMU/8000","PCMU/16000"),offer.replace("a=ptime:20","a=ptime:30"),offer.replace("a=sendrecv","a=inactive"),offer+"a=sendrecv\r\n",offer.replace("0 8","0 0")):
            with self.assertRaises(ValueError):parse_description(raw)
    def test_actual_udp(self):
        results=transport_test()
        self.assertEqual([x["codec"] for x in results],["PCMU","PCMA"])
        self.assertTrue(all(x["bidirectional"] and x["rejected"]==4 for x in results))
    def test_receive_rejects_wrong_source(self):
        with local_socket() as sender,local_socket() as receiver,local_socket() as stranger:
            p=Packet(0,1,2,3,bytes(SAMPLES)).wire()
            stranger.sendto(p,receiver.getsockname())
            # Use receive with the wrong peer queued, then a valid packet from the
            # same trusted sender. Loopback UDP usually preserves enqueue order;
            # isolate the wrong peer in a separate call with a short deadline.
            player=Playout(0,3,1,2)
            with self.assertRaises(TimeoutError):receive(receiver,sender.getsockname(),player,time.monotonic()+0.05)
            self.assertEqual(player.received,0)
            sender.sendto(p,receiver.getsockname())
            self.assertEqual(receive(receiver,sender.getsockname(),player,time.monotonic()+0.5),("queued",0))
            with self.assertRaises(ValueError):receive(receiver,("192.0.2.1",1234),player,time.monotonic()+0.5)
