import hashlib
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import mia_animation_084 as art
import mia_update
import mia_maintenance

class Animation084Tests(unittest.TestCase):
    def test_atlas_and_master(self):
        data=art.load_verified()
        self.assertIsNotNone(data)
        self.assertEqual(struct.unpack(">II",data[16:24]),(896,2464))
        self.assertEqual(set(i for group in art.SLOTS.values() for i in group),set(range(108)))
        self.assertEqual(hashlib.sha256(art.MASTER.read_bytes()).hexdigest(),art.MASTER_SHA256)
        with patch.dict("os.environ",{"MIA_USE_LEGACY_084":"1"}):
            self.assertIsNone(art.load_verified())

    def test_motion_and_visemes(self):
        from mia_sprite import CharacterArt, WalkCycle
        a=CharacterArt.__new__(CharacterArt)
        a.reconciled_084_data=art.load_verified()
        for clip,length in art.MOTION_LENGTHS.items():
            cycle=WalkCycle(lambda _:clip,(clip,),registered=True)
            cycle.lengths=dict(cycle.lengths,**art.MOTION_LENGTHS)
            cycle.start()
            for i in range(length):
                self.assertEqual(cycle.current(),(clip,i))
                self.assertEqual(a.source_for_frame("gym",clip,i),(art.SOURCE,art.position(clip,i)))
                cycle.advance()
            self.assertEqual(cycle.current(),(clip,0))
        for clip in ("idle","talk0","talk1","talk2","talk3"):
            for i in range(12 if clip=="idle" else 4):
                self.assertEqual(a.source_for_frame("gym",clip,i),(art.SOURCE,art.position(clip,i)))
        self.assertFalse(art.valid_state("gym","up",10))

    def test_unmanaged_identical_and_prior_release_adoption(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            path=root/"newly-shipped.py"
            path.write_bytes(b"old release")
            old=path.read_bytes()
            blob=hashlib.sha1(b"blob "+str(len(old)).encode()+b"\0"+old).hexdigest()
            new={"commit":"a"*40,"files":{path.name:hashlib.sha256(b"new release").hexdigest()}}
            with self.assertRaises(mia_update.UnmanagedCollision):
                mia_update.plan(root,new)
            changes=mia_update.plan(root,new,known_sources={path.name:blob})
            self.assertEqual(changes,[{"name":path.name,"existed":True,"install":True}])
            path.write_bytes(b"user file")
            with self.assertRaises(mia_update.UnmanagedCollision):
                mia_update.plan(root,new,known_sources={path.name:blob})
            path.write_bytes(b"new release")
            self.assertEqual(mia_update.plan(root,new),[])

    def test_prior_release_inventory(self):
        import json
        tree="b"*40
        def fetch(url,limit):
            if "/releases/tags/" in url:
                return json.dumps({"tag_name":"v0.8.4","draft":False,"prerelease":False}).encode()
            if "/commits/" in url:
                return json.dumps({"commit":{"tree":{"sha":tree}}}).encode()
            return json.dumps({"sha":tree,"truncated":False,"tree":[{"type":"blob","mode":"100644","path":"mia_animation_084.py","sha":"c"*40}]}).encode()
        self.assertEqual(mia_maintenance.prior_release_blobs("0.8.4",fetch),{"mia_animation_084.py":"c"*40})
