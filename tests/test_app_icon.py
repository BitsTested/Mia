import struct
import tempfile
import unittest
from pathlib import Path
from mia_app_icon import icon_bytes, icon_images, ensure_icon, SIZES
from mia_atlas_cleanup import SIGNATURE

class IconTests(unittest.TestCase):
    def test_icon_contains_all_actual_png_sizes(self):
        data=icon_bytes()
        self.assertEqual(struct.unpack_from("<HHH",data), (0,1,len(SIZES)))
        for i,(size,png) in enumerate(icon_images()):
            w,h,_,_,planes,bits,n,offset=struct.unpack_from("<BBBBHHII",data,6+16*i)
            self.assertEqual((w,h,planes,bits),(size,size,1,32))
            self.assertEqual(data[offset:offset+n],png)
            self.assertTrue(png.startswith(SIGNATURE))
            self.assertEqual(struct.unpack_from(">II",png,16),(size,size))
    def test_icon_reused_and_restored(self):
        with tempfile.TemporaryDirectory() as d:
            p=ensure_icon(d)
            self.assertEqual(p.name,"project-mia.ico")
            original=p.stat().st_mtime_ns
            self.assertEqual(ensure_icon(d),p)
            self.assertEqual(p.stat().st_mtime_ns,original)
            p.write_bytes(b"invalid")
            self.assertEqual(ensure_icon(d).read_bytes(),icon_bytes())
