import unittest
from abenext_engage.ai_policy import DEFAULTS
from abenext_engage.speech_test_policy import configuration,valid_chunk,MAX_INPUT


class SpeechTests(unittest.TestCase):
    def test_config_is_manual_and_bounded(self):
        event=configuration(DEFAULTS,"Urdu")
        self.assertIsNone(event["session"]["audio"]["input"]["turn_detection"])
        self.assertEqual(event["session"]["audio"]["input"]["format"],{"type":"audio/pcm","rate":24000})
        self.assertEqual(event["session"]["max_output_tokens"],128)
        self.assertEqual(event["session"]["tools"],[])
        with self.assertRaises(ValueError):
            configuration(DEFAULTS,"Other")

    def test_chunk_limits(self):
        self.assertEqual(valid_chunk(b"\x00"*4096,0,MAX_INPUT),4096)
        for data,count in ((b"x",0),(b"",0),(b"x"*16386,0),(b"xx",MAX_INPUT)):
            with self.assertRaises(ValueError):
                valid_chunk(data,count,MAX_INPUT)
