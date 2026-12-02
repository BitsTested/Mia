import io
import json
import sqlite3
import stat
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import mia_maintenance as maintenance
import mia_update
from mia_cognition import CognitiveMind

SHA = "a" * 40

def make_archive(extra=None, omit=None):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name in maintenance.REQUIRED:
            if name != omit:
                z.writestr(f"Mia-{SHA}/{name}", "synthetic test file")
        for name, data in extra or []:
            z.writestr(name, data)
    return buffer.getvalue()

class MaintenanceTests(unittest.TestCase):
    def test_memory_backup_preserves_cognitive_state(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = root / "mind.sqlite3"
            mind = CognitiveMind(source)
            try:
                mind.respond("/learn sample = blue")
                mind.respond("/remember I prefer quiet")
                mind.respond("/goal Practice Spanish")
                copy = maintenance.backup_database(source, root / "backups")
                restored = CognitiveMind(copy)
                try:
                    self.assertIn("blue", restored.respond("/ask sample"))
                    self.assertIn("quiet", restored.respond("/memory"))
                    self.assertEqual(restored.state()["active_goals"], 1)
                finally:
                    restored.close()
                mind.respond("/correct sample = red")
                self.assertIn("red", mind.respond("/ask sample"))
                with closing(sqlite3.connect(copy)) as snapshot:
                    self.assertEqual(snapshot.execute("SELECT fact FROM knowledge").fetchone()[0], "blue")
            finally:
                mind.close()

    def test_missing_db_not_created(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "absent.sqlite3"
            self.assertIsNone(maintenance.backup_database(path, Path(d) / "backups"))
            self.assertFalse(path.exists())

    def test_corrupt_db_fails_without_valid_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = root / "bad.sqlite3"
            source.write_bytes(b"not a database")
            with self.assertRaises(sqlite3.Error):
                maintenance.backup_database(source, root / "backups")
            self.assertEqual(list((root / "backups").iterdir()), [])

    def test_update_reuses_folder_and_preserves_memory(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            old = root / "Mia"
            old.mkdir()
            (old / "mia_cognition.py").write_text("old code")
            (old / "README.md").write_text("original")
            (old / "notes.txt").write_text("private")
            source = root / "mind.sqlite3"
            with closing(sqlite3.connect(source)) as db:
                db.execute("CREATE TABLE lesson (value TEXT)")
                db.execute("INSERT INTO lesson VALUES ('test')")
                db.commit()
            original = source.read_bytes()
            with patch.object(maintenance, "get_commit", return_value=SHA), patch.object(maintenance, "request_bytes", return_value=make_archive()):
                new, backup, created = maintenance.stage_update(old, source, root / "backups")
                self.assertTrue(created)
                self.assertTrue(backup.is_file())
                self.assertEqual(new, old)
                self.assertEqual((old / "MIA-SOURCE-COMMIT.txt").read_text().strip(), SHA)
                self.assertEqual((old / "README.md").read_text(), "synthetic test file")
                self.assertEqual((old / "notes.txt").read_text(), "private")
                self.assertEqual(source.read_bytes(), original)
                unchanged = (old / "README.md").stat().st_mtime_ns
                self.assertFalse(maintenance.stage_update(old, source, root / "backups")[2])
                self.assertEqual((old / "README.md").stat().st_mtime_ns, unchanged)
                self.assertTrue(maintenance.rollback_update(old))
                self.assertEqual((old / "README.md").read_text(), "original")
                self.assertEqual(source.read_bytes(), original)
                self.assertFalse(maintenance.rollback_update(old))

    def test_multiple_updates_keep_single_delta_and_remove_obsolete(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            app = root / "app"
            app.mkdir()
            (app / "mia_cognition.py").write_text("v0")
            (app / "README.md").write_text("unchanged")
            (app / "unmanaged.txt").write_text("keep")
            stage = root / "stage"
            stage.mkdir()
            (stage / "mia_cognition.py").write_text("v1")
            (stage / "README.md").write_text("unchanged")
            (stage / "new.py").write_text("new")
            original_mtime = (app / "README.md").stat().st_mtime_ns
            with mia_update.update_lock(app) as ctl:
                mia_update.apply(app, ctl, stage, SHA)
                (stage / "mia_cognition.py").write_text("v2")
                (stage / "new.py").unlink()
                mia_update.apply(app, ctl, stage, "b"*40)
                self.assertFalse((app / "new.py").exists())
                self.assertEqual((app / "README.md").stat().st_mtime_ns, original_mtime)
                self.assertEqual((app / "unmanaged.txt").read_text(), "keep")
                self.assertTrue((ctl / "rollback").is_dir())
                self.assertFalse((ctl / "pending").exists())
                self.assertTrue(mia_update.rollback(app, ctl))
                self.assertEqual((app / "mia_cognition.py").read_text(), "v1")
                self.assertEqual((app / "new.py").read_text(), "new")

    def test_failed_update_restores_changed_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            app, stage = root / "app", root / "stage"
            app.mkdir(); stage.mkdir()
            (app / "mia_cognition.py").write_text("original")
            (stage / "mia_cognition.py").write_text("updated")
            real_write = mia_update.write_atomic
            def fail_once(path,data,scratch):
                if path == app / mia_update.MANIFEST:
                    raise OSError("simulated write failure")
                return real_write(path,data,scratch)
            with mia_update.update_lock(app) as ctl:
                with patch.object(mia_update,"write_atomic",side_effect=fail_once):
                    with self.assertRaises(OSError):
                        mia_update.apply(app,ctl,stage,SHA)
                self.assertEqual((app / "mia_cognition.py").read_text(),"original")
                self.assertFalse((ctl / "pending").exists())

    def test_unmanaged_collision_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            app, stage = root / "app", root / "stage"
            app.mkdir(); stage.mkdir()
            (app / "personal.txt").write_text("private")
            (stage / "personal.txt").write_text("new")
            with mia_update.update_lock(app) as ctl:
                with self.assertRaises(ValueError):
                    mia_update.apply(app,ctl,stage,SHA)
            self.assertEqual((app / "personal.txt").read_text(),"private")

    def test_archive_traversal_and_private_data_rejected(self):
        for path in ("../escape.py", "C:/unsafe.py", "folder\\bad.py", "NUL.txt",
                     "private.sqlite3", ".mia/mind.sqlite3"):
            with self.subTest(path=path), tempfile.TemporaryDirectory() as d:
                data = make_archive([(f"Mia-{SHA}/{path}", "bad")])
                with self.assertRaises(ValueError):
                    maintenance.safe_extract(io.BytesIO(data), Path(d), SHA)

    def test_symlink_and_missing_required_files_rejected(self):
        link = zipfile.ZipInfo(f"Mia-{SHA}/link")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for data in (make_archive([(link, "elsewhere")]), make_archive(omit="mia_mind.py")):
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(ValueError):
                    maintenance.safe_extract(io.BytesIO(data), Path(d), SHA)

    def test_commit_validation(self):
        with patch.object(maintenance, "request_bytes", return_value=json.dumps({"sha":"bad"}).encode()):
            with self.assertRaises(ValueError):
                maintenance.get_commit()
