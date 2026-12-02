"""Offline sprite state checks; no display, microphone or model required."""
import base64
import struct
import unittest
from mia_sprite import ASSET, DIRECTIONS, WALK_SEQUENCE, WalkCycle

class SpriteTests(unittest.TestCase):
    def test_direction_committed_until_reply(self):
        choices=iter(("left","left","left","up","right","down"))
        calls=[]
        def choose(options):
            self.assertEqual(options,DIRECTIONS)
            result=next(choices)
            calls.append(result)
            return result
        cycle=WalkCycle(choose)
        for expected in ("left","left","left","up","right","down"):
            self.assertEqual(cycle.start(),(expected,0))
            for frame in WALK_SEQUENCE[1:]*1:
                self.assertEqual(cycle.advance(),(expected,frame))
            for _ in range(40):
                self.assertEqual(cycle.advance()[0],expected)
                self.assertEqual(cycle.start()[0],expected)
            self.assertEqual(cycle.stop(),("down",0))
            self.assertEqual(cycle.advance(),("down",0))
        self.assertEqual(calls,["left","left","left","up","right","down"])

    def test_sprite_sheet_dimensions(self):
        data=base64.b64decode(ASSET.read_text().strip(),validate=True)
        self.assertEqual(data[:8],b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II",data[16:24]),(96,192))

if __name__=="__main__":
    unittest.main()
