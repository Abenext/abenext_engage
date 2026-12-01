import struct
import unittest
from media.openai_voice_turn import resample

class OpenAIVoiceTurnTests(unittest.TestCase):
    def test_resample_constant(self):
        src=struct.pack("<1600h",*([1234]*1600))
        result=resample(src)
        self.assertEqual(len(result),4800)
        self.assertEqual(struct.unpack("<2400h",result),(1234,)*2400)

    def test_bounds(self):
        for data in (b"",b"x"*3201,b"x"*256002):
            with self.assertRaises(ValueError):resample(data)
