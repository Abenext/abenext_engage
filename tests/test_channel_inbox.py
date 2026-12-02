import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from abenext_engage.channel_inbox import rehearsal_event,enqueue,process,status
from abenext_engage.channel_intake import decode
import hashlib
import hmac

class InboxTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.private=Path(self.tmp.name)
        self.source={"status":"Ready for Preview","language":"English","source_type":"FAQ","question":"Fictional callback test","content":"Never persist this answer"}
    def record(self,event="TEST-123",channel="whatsapp",revision="a"*64,modified="1",key=b"k"*32):
        return rehearsal_event(key,channel,"123",revision,event,modified,"English")
    def test_replay_and_process(self):
        record=self.record()
        entry,duplicate=enqueue(self.private,record)
        self.assertFalse(duplicate)
        self.assertEqual(entry["state"],"Queued")
        self.assertEqual(process(self.private,record,self.source)["match_status"],"FAQ match")
        entry,duplicate=enqueue(self.private,record)
        self.assertTrue(duplicate)
        self.assertEqual(entry["state"],"Processed")
        with patch("abenext_engage.channel_inbox.rehearse",side_effect=AssertionError("Must not reprocess")):
            self.assertEqual(process(self.private,record,self.source)["state"],"Processed")
        self.assertEqual(status(self.private)["total"],1)
        self.assertNotIn(b"Never persist this answer",(self.private/"engage-synthetic-inbox.sqlite3").read_bytes())
    def test_conflicts_and_isolation(self):
        enqueue(self.private,self.record())
        for changed in (self.record(revision="b"*64),self.record(modified="2")):
            with self.assertRaises(ValueError):enqueue(self.private,changed)
        enqueue(self.private,self.record(channel="messenger"))
        enqueue(self.private,self.record(key=b"j"*32))
        self.assertEqual(status(self.private)["total"],3)
    def test_limit_and_pending(self):
        with patch("abenext_engage.channel_inbox.MAX_RECORDS",1):
            record=self.record()
            enqueue(self.private,record)
            with self.assertRaises(ValueError):enqueue(self.private,self.record(event="TEST-OTHER"))
            self.assertTrue(enqueue(self.private,record)[1])
            self.assertEqual(status(self.private)["queued"],1)
    def test_decode_malformed(self):
        for body in (b'{"object":"page","entry":[1]}',b'{"object":"page","object":"page","entry":[]}',b'{"object":"page","entry":null}'):
            signature="sha256="+hmac.new(b"test",body,hashlib.sha256).hexdigest()
            with self.assertRaises(ValueError):decode("messenger",body,signature,"test","123")
