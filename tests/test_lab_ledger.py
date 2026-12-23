"""Disposable ledgers only. No desktop databases, profile names or model calls."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest

from cognitive_lab.ledger import Ledger


class LabLedgerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.now = 1700000000

    def open(self, profile="fixture", **settings):
        return Ledger(self.root, profile, clock=lambda: self.now, **settings)

    def test_default_deny_writes_and_forbid_model_content(self):
        with self.open() as db:
            item = db.save("Private fixture.", authorized=True)
            for operation in (lambda: db.save("Guess.", authorized="yes"),
                              lambda: db.correct(item, "Replace.", authorized=1),
                              lambda: db.forget(item), lambda: db.resolve(item),
                              lambda: db.purge_expired(), lambda: db.backup(),
                              lambda: Ledger.restore(self.root, "fixture", "bogus")):
                with self.assertRaises(PermissionError):
                    operation()
            for kwargs in (dict(source="assistant"), dict(category="working"),
                           dict(confidence=float("nan")), dict(importance=2.0),
                           dict(entities="abc"), dict(expires_at=self.now)):
                with self.assertRaises(ValueError):
                    db.save("Synthetic", authorized=True, **kwargs)
            self.assertIsNone(db.inspect(item)["last_retrieved"])
            self.assertEqual(1, len(db.records()))

    def test_intervals_after_restart_temporary_facts_and_two_profiles(self):
        # Advance an injected wall clock. This is not 30 days of real use.
        start = self.now
        ids = {}
        for profile, value in (("A", "North"), ("B", "South")):
            with self.open(profile) as db:
                ids[profile] = db.save(value, key="depot", entities=["almacén"], authorized=True)
                db.save("Temporary", category="episodic", authorized=True, expires_at=start+86400)
        for seconds in (3600, 86400, 7*86400, 30*86400):
            self.now = start + seconds
            for profile in ids:
                with self.open(profile) as db:
                    hit, = db.search("¿Cuál es mi almacén?")
                    self.assertEqual(ids[profile], hit["id"])
                    self.assertEqual("North" if profile == "A" else "South", hit["text"])
                    self.assertEqual(start, hit["created_at"])
                    self.assertEqual(seconds < 86400, bool(db.search("Temporary")))
                    self.assertNotIn("history", hit)
                    self.assertIsNone(hit["last_retrieved"])
        with self.open("A") as db:
            self.assertIsNone(db.inspect(ids["B"]))
            self.assertEqual(1, db.purge_expired(authorized=True))
            self.assertFalse(db.forget(ids["B"], authorized=True))
            with self.assertRaises(ValueError):
                db.save("Cross profile link", related=[ids["B"]], authorized=True)
            self.assertEqual(1, len(db.records()))

    def test_inspection_dedup_correction_and_no_stale_alias(self):
        with self.open() as db:
            item = db.save("Blue tile", key="item", entities=["azul"], authorized=True)
            self.assertEqual(item, db.save("Blue    tile", key="item", authorized=True))
            self.assertIsNone(db.search("Blue tile")[0]["last_retrieved"])
            self.assertEqual(self.now, db.search("Blue", record_access=True)[0]["last_retrieved"])
            self.now += 15
            self.assertEqual(item, db.correct(item, "Green tile", authorized=True, entities=["verde"]))
            self.assertEqual([], db.search("Blue azul"))
            self.assertEqual(item, db.search("verde")[0]["id"])
        with self.open() as db:
            info = db.inspect(item)
            self.assertEqual("Green tile", info["text"])
            self.assertEqual("Blue tile", info["history"][0]["old_text"])
            self.assertEqual(self.now, info["history"][0]["replaced_at"])
            self.assertIsNone(info["last_retrieved"])
            self.assertTrue(db.forget(item, authorized=True))
            self.assertIsNone(db.inspect(item))
            self.assertEqual([], db.search("Green"))
        with closing(sqlite3.connect(db.path)) as check:
            self.assertEqual([], check.execute("SELECT * FROM history").fetchall())

    def test_same_slot_conflicts_exposed_even_if_query_only_matches_one(self):
        with self.open() as db:
            a = db.save("Left", key="owner/side", authorized=True)
            b = db.save("Right", key="owner/side", authorized=True)
            c = db.save("Left", key="guest/side", authorized=True, related=[a, b])
            self.assertEqual("conflict", db.search("Right", limit=1)[0]["status"])
            self.assertEqual("confirmed", db.inspect(c)["status"])
            with self.assertRaises(ValueError):
                db.correct(a, "Right", authorized=True)
            self.assertEqual(1, db.resolve(b, authorized=True))
            self.assertEqual([b], db.inspect(c)["related"])
            self.assertIsNone(db.inspect(a))
            self.assertEqual("confirmed", db.inspect(b)["status"])
            self.assertEqual([c], [r["id"] for r in db.search("Left")])

    def test_expiration_never_extended_on_repeated_save(self):
        with self.open() as db:
            original = db.save("Trial", authorized=True)
            self.assertEqual(original, db.save("Trial", authorized=True, expires_at=self.now+1))
            self.assertEqual(original, db.save("Trial", authorized=True, expires_at=self.now+5))
            child = db.save("Child", related=[original], authorized=True)
            self.now += 1
            self.assertIsNone(db.inspect(original))
            self.assertEqual([], db.inspect(child)["related"])
            self.assertEqual([], db.search("Trial"))
            with self.assertRaises(KeyError):
                db.correct(original, "changed", authorized=True)
            second = db.save("Trial", authorized=True)
            self.assertNotEqual(second, original)
            self.assertEqual(1, db.purge_expired(authorized=True))
            self.assertEqual(second, db.search("Trial")[0]["id"])

    def test_scored_recall_and_fallback_match(self):
        observations = []
        for mode in (True, False):
            with self.open(use_fts=mode) as db:
                for i, cat in enumerate(("episodic", "autobiographical", "semantic", "procedural", "preference")):
                    db.save("Cedar park " + str(i), category=cat, importance=i / 5, authorized=True)
                self.assertEqual([], db.search("the of ?"))
                self.assertEqual([], db.search("'* NEAR nonexistent OR 9"))
                with self.assertRaises(ValueError):
                    db.search("park", limit=-1)
                found = db.search("Cedar park", limit=3)
                self.assertEqual(3, len(found))
                self.assertEqual("preference", found[0]["category"])
                self.assertTrue(all(0 <= row["score"] <= 1 for row in found))
                observations.append(found)
        self.assertEqual(observations[0], observations[1])

    def test_large_equal_rank_fts_shortlist_keeps_newest_and_has_stable_ties(self):
        with self.open() as db:
            ids = [db.save(f"Parcel {n}", authorized=True) for n in range(150)]
            self.assertEqual(ids[-1], db.search("Parcel", limit=1)[0]["id"])
            self.now += 1
            db.correct(ids[0], "Parcel revised", authorized=True)
            self.assertEqual([ids[0], ids[-1]], [r["id"] for r in db.search("Parcel", limit=2)])
        with self.open(use_fts=False) as db:
            self.assertEqual([ids[0], ids[-1]], [r["id"] for r in db.search("Parcel", limit=2)])

    def test_concurrent_dedup_and_exclusive_recovery(self):
        with self.open() as db:
            with ThreadPoolExecutor(max_workers=4) as pool:
                ids = list(pool.map(lambda _: db.save("Orchard", authorized=True), range(20)))
            self.assertEqual(1, len(set(ids)))
            backup = db.backup(authorized=True)
            with self.assertRaises(OSError):
                Ledger.restore(self.root, "fixture", backup, authorized=True)
        with self.open() as db:
            self.assertEqual(ids[0], db.search("Orchard")[0]["id"])

    def test_corruption_fails_closed_and_explicit_recovery_preserves_damaged_copy(self):
        with self.open() as db:
            key = db.save("Backed-up orchard", authorized=True)
            backup = db.backup(authorized=True)
        damaged = b"synthetic corrupt bytes" * 100
        db.path.write_bytes(damaged)
        with self.assertRaises(sqlite3.DatabaseError):
            self.open()
        self.assertEqual(damaged, db.path.read_bytes())
        with self.assertRaises(PermissionError):
            Ledger.restore(self.root, "other", backup, authorized=True)
        old = Ledger.restore(self.root, "fixture", backup, authorized=True)
        self.assertEqual(damaged, old.read_bytes())
        with self.open() as db:
            self.assertEqual(key, db.search("orchard")[0]["id"])
            self.assertEqual("Backed-up orchard", db.inspect(key)["text"])

    def test_bad_snapshot_and_pending_journal_preserve_live_database(self):
        with self.open() as db:
            db.save("Snapshot", authorized=True)
            saved = db.backup(authorized=True)
        original = db.path.read_bytes()
        journal = Path(str(db.path)+"-journal")
        journal.write_bytes(b"Pending")
        with self.assertRaises(sqlite3.DatabaseError):
            Ledger.restore(self.root, "fixture", saved, authorized=True)
        self.assertEqual(b"Pending", journal.read_bytes())
        journal.unlink()
        saved.write_bytes(b"damaged")
        with self.assertRaises(ValueError):
            Ledger.restore(self.root, "fixture", saved, authorized=True)
        self.assertEqual(original, db.path.read_bytes())

    def test_known_v1_backed_up_before_migration_unknown_schemas_rejected(self):
        with self.open() as db:
            rid = db.save("Ridge", authorized=True)
        with closing(sqlite3.connect(db.path)) as old, old:
            old.execute("ALTER TABLE items DROP COLUMN last_retrieved")
            old.execute("PRAGMA user_version=1")
        with self.open() as db:
            self.assertEqual(rid, db.search("Ridge")[0]["id"])
            self.assertIsNone(db.inspect(rid)["last_retrieved"])
            copy, = db.folder.glob("snapshot-*.sqlite3")
            with closing(sqlite3.connect(copy)) as saved:
                self.assertEqual(1, saved.execute("PRAGMA user_version").fetchone()[0])
        with closing(sqlite3.connect(db.path)) as bad, bad:
            bad.execute("PRAGMA user_version=700")
        before = db.path.read_bytes()
        with self.assertRaises(sqlite3.DatabaseError):
            self.open()
        self.assertEqual(before, db.path.read_bytes())

    def test_cross_profile_file_copy_rejected_even_when_checksum_matches(self):
        with self.open("A") as db:
            db.save("Private grove", authorized=True)
            backup = db.backup(authorized=True)
        with self.open("B") as other:
            own_path = other.path
        other_backup = own_path.parent / backup.name
        other_backup.touch(mode=0o600)
        other_backup.write_bytes(backup.read_bytes())
        with self.assertRaises(sqlite3.DatabaseError):
            Ledger.restore(self.root, "B", other_backup, authorized=True)
        with self.open("B") as other:
            self.assertEqual([], other.records())

    @unittest.skipIf(os.name != "posix", "POSIX permission checks")
    def test_private_modes_opaque_profile_and_symlink_refusal(self):
        with self.open("../not-a-path") as db:
            self.assertEqual(self.root, db.folder.parent)
            self.assertEqual(0o700, db.folder.stat().st_mode & 0o777)
            self.assertEqual(0o600, db.path.stat().st_mode & 0o777)
        outside = self.root / "other.sqlite3"
        db.path.rename(outside)
        db.path.symlink_to(outside)
        with self.assertRaises(PermissionError):
            self.open("../not-a-path")


def benchmark():
    """Disposable lookup timing. Controlled clock changes affect retention only."""
    import json
    import math
    import platform
    import statistics
    import time

    def timing(values):
        return {k: round(v, 4) for k, v in (
            ("median", statistics.median(values)),
            ("p90", sorted(values)[math.ceil(len(values)*.90)-1]),
            ("p95", sorted(values)[math.ceil(len(values)*.95)-1]),
            ("max", max(values)))}

    print(json.dumps({"host": platform.system(), "architecture": platform.machine(),
                      "python": platform.python_version(), "sqlite": sqlite3.sqlite_version}))
    with tempfile.TemporaryDirectory() as root:
        now = 1700000000
        for account in ("A", "B"):
            with Ledger(root, account, clock=lambda: now) as db:
                for i in range(256):
                    db.save(f"Parcel {i} for {account}", entities=[f"bulto{i}", f"crate{i}"], authorized=True)
        for use_fts in (True, False):
            measurements, opens = [], []
            successes = 0
            for elapsed in (3600, 86400, 7*86400, 30*86400):
                for account in ("A", "B"):
                    start = time.perf_counter()
                    with Ledger(root, account, clock=lambda: now+elapsed, use_fts=use_fts) as db:
                        opens.append((time.perf_counter() - start)*1000)
                        for i in range(0, 256, 8):
                            for query in (f"Do you recall crate{i}?", f"¿Recuerdas bulto{i}?"):
                                start = time.perf_counter()
                                hits = db.search(query)
                                measurements.append((time.perf_counter()-start)*1000)
                                successes += [r["text"] for r in hits] == [f"Parcel {i} for {account}"]
            print(json.dumps({"fts": db.fts, "db_bytes_one_profile": db.path.stat().st_size,
                              "hits": successes, "count": len(measurements),
                              "open_ms": timing(opens), "lookup_ms": timing(measurements)}))


def inspector_smoke():
    import tkinter as tk
    from unittest.mock import patch
    from cognitive_lab.ledger import launch_inspector

    with tempfile.TemporaryDirectory() as folder, Ledger(folder, "test") as ledger:
        rid = ledger.save("Grove", authorized=True)
        window = launch_inspector(ledger)
        try:
            _, table, details, controls = window.winfo_children()
            _, edit, delete = controls.winfo_children()
            table.selection_set(rid)
            window.update()
            assert "Grove" in details.get("1.0", "end")
            with patch("tkinter.simpledialog.askstring", return_value="Hollow"):
                edit.invoke()
            assert ledger.inspect(rid)["text"] == "Hollow"
            table.selection_set(rid)
            window.update()
            with patch("tkinter.messagebox.askyesno", side_effect=[False, True]):
                delete.invoke()
                assert ledger.inspect(rid)
                delete.invoke()
                assert ledger.inspect(rid) is None
        finally:
            window.destroy()
    print("Inspector selection, correction, declined and confirmed deletion passed.")


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--benchmark"]:
        benchmark()
    elif sys.argv[1:] == ["--inspector-smoke"]:
        inspector_smoke()
    else:
        unittest.main()
