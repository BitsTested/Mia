import base64
import struct
import unittest
from mia_lipsync import mouth_frame, parse_event
from mia_sprite import ASSET

class LipSyncTests(unittest.TestCase):
    def test_sound_categories_and_silence(self):
        self.assertEqual(mouth_frame(0),0)
        self.assertEqual(mouth_frame(21),0)
        for n in (3,7,8,10):
            self.assertEqual(mouth_frame(n),3)
        for n in (1,2,4,9,11,12):
            self.assertEqual(mouth_frame(n),2)
        self.assertEqual(mouth_frame(18),1)
        self.assertTrue(all(0<=mouth_frame(n)<=3 for n in range(22)))
        self.assertEqual(mouth_frame(-1),0)
        self.assertEqual(mouth_frame(99),0)

    def test_parse_engine_event(self):
        self.assertEqual(parse_event("V|7|155|85\n"),{"id":7,"position_ms":155,"duration_ms":85})
        for line in ("BEGIN","END","V|99|1|2","V|0|-1|2","V|0|1|999999","V|x|2|3"):
            self.assertIsNone(parse_event(line))

    def test_portrait_asset(self):
        data=base64.b64decode(ASSET.with_name("mia-portrait.png.b64").read_text().strip(),validate=True)
        self.assertEqual(data[:8],b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II",data[16:24]),(384,96))
