"""Focused exact-baseline ownership regressions; no real user data."""
import json
from pathlib import Path
import tempfile
import unittest
import mia_update as update
from mia_084_bridge import validate_recovery


class Verified084PlannerTests(unittest.TestCase):
    def test_exact_baseline_owns_only_verified_bytes_and_rolls_back_without_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"app";root.mkdir()
            staged=Path(d)/"candidate";staged.mkdir()
            (root/"mia_cognition.py").write_bytes(b"original")
            (root/"obsolete.txt").write_bytes(b"old")
            (root/"notes.txt").write_bytes(b"private unrelated")
            (staged/"mia_cognition.py").write_bytes(b"replacement")
            (staged/"new.txt").write_bytes(b"new")
            old={"commit":"a"*40,"files":{n:update.digest(root/n) for n in ("mia_cognition.py","obsolete.txt")}}
            new=update.source_manifest(staged,"b"*40)
            self.assertIsNone(update.load_manifest(root))
            with update.update_lock(root) as control:
                changed,count=update.apply(root,control,staged,"b"*40,verified_baseline=old)
                self.assertTrue(changed)
                self.assertEqual(count,3)
                validate_recovery(root,control,old,new)
                self.assertTrue(update.rollback(root,control))
            self.assertIsNone(update.load_manifest(root))
            self.assertFalse((root/update.COMMIT_MARKER).exists())
            self.assertEqual((root/"mia_cognition.py").read_bytes(),b"original")
            self.assertEqual((root/"obsolete.txt").read_bytes(),b"old")
            self.assertFalse((root/"new.txt").exists())
            self.assertEqual((root/"notes.txt").read_bytes(),b"private unrelated")

    def test_modified_legacy_and_identical_unknown_collision_are_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            known=root/"mia_cognition.py"
            known.write_bytes(b"shipped")
            old={"commit":"a"*40,"files":{"mia_cognition.py":update.digest(known)}}
            new={"commit":"b"*40,"files":{"mia_cognition.py":"f"*64,"new.txt":"e"*64}}
            known.write_bytes(b"modified")
            with self.assertRaises(update.UnmanagedCollision):
                update.plan(root,new,verified_baseline=old)
            known.write_bytes(b"shipped")
            extra=root/"new.txt";extra.write_bytes(b"identical to incoming")
            new["files"]["new.txt"]=update.digest(extra)
            with self.assertRaises(update.UnmanagedCollision):
                update.plan(root,new,verified_baseline=old)
            self.assertEqual(extra.read_bytes(),b"identical to incoming")

    def test_recovery_refuses_mismatched_and_corrupt_journal(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"app";root.mkdir()
            staged=Path(d)/"candidate";staged.mkdir()
            (root/"file.txt").write_bytes(b"old")
            old=update.source_manifest(root,"a"*40)
            (staged/"file.txt").write_bytes(b"new")
            new=update.source_manifest(staged,"b"*40)
            with update.update_lock(root) as control:
                update.apply(root,control,staged,"b"*40,verified_baseline=old)
                journal=control/"rollback"/"journal.json"
                original=journal.read_bytes()
                record=json.loads(original)
                record["target_commit"]="c"*40
                journal.write_text(json.dumps(record))
                with self.assertRaises(ValueError):
                    validate_recovery(root,control,old,new)
                journal.write_bytes(original)
                (control/"rollback"/"files"/"file.txt").write_bytes(b"corrupt")
                with self.assertRaises(ValueError):
                    validate_recovery(root,control,old,new)
                self.assertEqual((root/"file.txt").read_bytes(),b"new")

if __name__=="__main__":
    unittest.main()
