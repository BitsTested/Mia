import io
import hashlib
import json
import sqlite3
import stat
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

import mia_maintenance as maintenance
import mia_update
from mia_character import EXERCISE_ASSET, EXERCISE_SHA256, GBA_RUNTIME_ASSET, GBA_RUNTIME_SHA256
from mia_cognition import CognitiveMind

SHA = "a" * 40

def make_archive(extra=None, omit=None):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name in maintenance.REQUIRED:
            if name != omit:
                z.writestr(f"Mia-{SHA}/{name}", "synthetic test file")
        for name, data in extra or []:
            if isinstance(name,str) and "\\" in name:
                # ZipInfo normalizes Windows separators on construction; preserve
                # malicious raw member names when building the test archive.
                raw = zipfile.ZipInfo(name)
                raw.filename = name
                z.writestr(raw, data)
            else:
                z.writestr(name, data)
    return buffer.getvalue()

class MaintenanceTests(unittest.TestCase):
    def test_interrupted_or_unapproved_download_never_reaches_memory_backup(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            app = root / "app"
            app.mkdir()
            source = app / "mia_cognition.py"
            source.write_text("installed code", encoding="utf-8")
            with patch.object(maintenance,"backup_profiles") as backup:
                with patch.object(maintenance,"request_bytes",side_effect=URLError("interrupted download")):
                    with self.assertRaises(URLError):
                        maintenance.stage_update(app,target_sha=SHA,expected_tree="b"*40)
                with patch.object(maintenance,"request_bytes",return_value=make_archive()):
                    with self.assertRaisesRegex(ValueError,"approved Git tree"):
                        maintenance.stage_update(app,target_sha=SHA,expected_tree="b"*40)
                backup.assert_not_called()
            self.assertEqual(source.read_text(encoding="utf-8"), "installed code")
            self.assertFalse(mia_update.rollback_available(app))
            self.assertFalse(list((app/mia_update.CONTROL).glob("stage-*")))

    def test_release_git_tree_requires_exact_bytes_and_mode(self):
        # Git calculated this tree ID independently using git hash-object.
        expected = "0d3e0081d8cfd1760512dff6521f4a412702aaa1"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "tools").mkdir()
            (root / "README.md").write_bytes(b"original\n")
            launcher = root / "tools" / "launch.cmd"
            launcher.write_bytes(b"echo ready\r\n")
            modes = {"README.md":"100644","tools/launch.cmd":"100755"}
            maintenance.verify_git_tree(root, modes, expected)
            with self.assertRaisesRegex(ValueError,"approved Git tree"):
                maintenance.verify_git_tree(root, dict(modes, **{"tools/launch.cmd":"100644"}), expected)
            launcher.write_bytes(b"echo ready\n")
            with self.assertRaisesRegex(ValueError,"approved Git tree"):
                maintenance.verify_git_tree(root, modes, expected)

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
                self.assertEqual(new, old.resolve())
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

    def test_extracted_desktop_archive_can_update_and_roll_back(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            app, stage = root / "app", root / "stage"
            app.mkdir()
            stage.mkdir()
            (app / "mia_wardrobe.py").write_text("previous shipped file")
            (stage / "mia_wardrobe.py").write_text("new shipped file")
            (app / "mind.sqlite3").write_bytes(b"local memory fixture")
            with mia_update.update_lock(app) as ctl:
                self.assertEqual(mia_update.apply(app, ctl, stage, SHA), (True, 1))
                self.assertEqual((app / "mia_wardrobe.py").read_text(), "new shipped file")
                self.assertTrue(mia_update.rollback(app, ctl))
            self.assertEqual((app / "mia_wardrobe.py").read_text(), "previous shipped file")
            self.assertEqual((app / "mind.sqlite3").read_bytes(), b"local memory fixture")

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

    def test_unpackaged_runtime_tool_adoption_preserves_private_collisions(self):
        name = "tools/install_managed_ollama.py"
        shipped = b"versioned tool fixture"
        known_hashes = (hashlib.sha256(b"earlier shipped version").hexdigest(), hashlib.sha256(shipped).hexdigest())
        with tempfile.TemporaryDirectory() as d, patch.dict(mia_update.LEGACY_SOURCE_HASHES, {name: known_hashes}):
            root = Path(d)
            app, stage = root / "app", root / "stage"
            (app / "tools").mkdir(parents=True)
            (stage / "tools").mkdir(parents=True)
            existing, candidate = app / name, stage / name
            candidate.write_bytes(shipped)
            with mia_update.update_lock(app) as control:
                existing.write_bytes(b"a private file with the same name")
                with self.assertRaisesRegex(ValueError, "unmanaged local file"):
                    mia_update.apply(app, control, stage, SHA)
                self.assertEqual(existing.read_bytes(), b"a private file with the same name")
                existing.write_bytes(shipped)
                original_mtime = existing.stat().st_mtime_ns
                self.assertEqual(mia_update.apply(app, control, stage, SHA), (True, 0))
                self.assertEqual(existing.stat().st_mtime_ns, original_mtime)
                candidate.write_bytes(b"new managed version")
                self.assertEqual(mia_update.apply(app, control, stage, "b" * 40), (True, 1))
                self.assertTrue(mia_update.rollback(app, control))
                self.assertEqual(existing.read_bytes(), shipped)

    def test_extracted_animation_atlases_are_adopted_only_with_the_shipped_hashes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {}
            for asset, digest in ((EXERCISE_ASSET, EXERCISE_SHA256), (GBA_RUNTIME_ASSET, GBA_RUNTIME_SHA256)):
                name = f"assets/sprites/character/{asset.name}"
                existing = root / name
                existing.parent.mkdir(parents=True, exist_ok=True)
                existing.write_bytes(asset.read_bytes())
                files[name] = digest
            installed = {"commit": SHA, "files": files}
            self.assertEqual(mia_update.plan(root, installed), [])
            existing.write_bytes(b"unmanaged artwork")
            with self.assertRaisesRegex(ValueError, "unmanaged local file"):
                mia_update.plan(root, installed)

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

    def test_version_jump_with_real_archive_and_family_backups(self):
        from mia_release import Release, installed_version
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            app=root/"Mia"; app.mkdir()
            (app/"mia_cognition.py").write_text("old")
            (app/"MIA-VERSION.txt").write_text("0.7.0")
            (app/"local-notes.txt").write_text("preserve")
            data=root/"private"; data.mkdir()
            profiles=data/"profiles"; profiles.mkdir()
            databases=[data/"mind.sqlite3",profiles/("b"*32+".sqlite3")]
            for index,path in enumerate(databases):
                with closing(sqlite3.connect(path)) as db:
                    db.execute("CREATE TABLE memory (value TEXT)")
                    db.execute("INSERT INTO memory VALUES (?)",(str(index),))
                    db.commit()
            original=[p.read_bytes() for p in databases]
            archive=make_archive([(f"Mia-{SHA}/MIA-VERSION.txt","0.9.0"),(f"Mia-{SHA}/mia_desktop.pyw","pass")])
            with patch.object(maintenance,"request_bytes",return_value=archive):
                _,backup,changed=maintenance.stage_update(app,databases[0],root/"backups",target_sha=SHA,expected_version="0.9.0")
                self.assertTrue(changed)
                self.assertEqual(installed_version(app),"0.9.0")
                self.assertEqual([p.read_bytes() for p in databases],original)
                self.assertEqual((app/"local-notes.txt").read_text(),"preserve")
                self.assertTrue(backup.is_file())
                profile_copies=list((root/"backups"/"automatic"/"profiles"/("b"*32)).glob("*.sqlite3"))
                self.assertEqual(len(profile_copies),1)
                with closing(sqlite3.connect(profile_copies[0])) as db:
                    self.assertEqual(db.execute("SELECT value FROM memory").fetchone(),("1",))
                self.assertFalse(maintenance.stage_update(app,databases[0],root/"backups",target_sha=SHA,expected_version="0.9.0")[2])
            self.assertTrue(maintenance.rollback_update(app))
            self.assertEqual(installed_version(app),"0.7.0")
            self.assertEqual([p.read_bytes() for p in databases],original)

    def test_wrong_release_version_never_replaces_files(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); app=root/"app"; app.mkdir()
            (app/"mia_cognition.py").write_text("original")
            (app/"MIA-VERSION.txt").write_text("0.7.0")
            archive=make_archive([(f"Mia-{SHA}/MIA-VERSION.txt","0.8.0"),(f"Mia-{SHA}/mia_desktop.pyw","pass")])
            with patch.object(maintenance,"request_bytes",return_value=archive):
                with self.assertRaises(ValueError):
                    maintenance.stage_update(app,root/"missing.sqlite3",root/"backups",target_sha=SHA,expected_version="0.9.0")
            self.assertEqual((app/"mia_cognition.py").read_text(),"original")
            self.assertEqual((app/"MIA-VERSION.txt").read_text(),"0.7.0")

    def test_application_lock_prevents_update_while_open(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"mia_cognition.py").write_text("original")
            with mia_update.update_lock(root,"application.lock"):
                with patch.object(maintenance,"request_bytes") as download:
                    with self.assertRaises(OSError):
                        maintenance.stage_update(root,root/"missing.sqlite3",root/"backups")
                    download.assert_not_called()

    def test_recovery_of_interrupted_transaction(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); app=root/"app"; app.mkdir()
            (app/"mia_cognition.py").write_text("partially installed")
            with mia_update.update_lock(app) as ctl:
                pending=ctl/"pending"
                (pending/"files").mkdir(parents=True)
                (pending/"files"/"mia_cognition.py").write_text("original")
                (app/"new.py").write_text("incomplete")
                (pending/"journal.json").write_text(json.dumps({"changes":[
                    {"name":"mia_cognition.py","existed":True,"install":True},
                    {"name":"new.py","existed":False,"install":True}]}))
                mia_update.finish(app,ctl)
                self.assertEqual((app/"mia_cognition.py").read_text(),"original")
                self.assertFalse((app/"new.py").exists())
                self.assertFalse(pending.exists())
