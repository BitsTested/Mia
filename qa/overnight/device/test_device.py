"""Negative-path checks independent of Windows drivers or downloaded model files."""
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
sys.path.append(str(build.ROOT))
import launch
from meters import gpu_headroom, Report


class Device(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()

    def test_reproducible_and_no_user_material(self):
        checkpoint = os.getenv("SOURCE", "HEAD")
        first = build.build(self.tmp/"one", checkpoint)
        second = build.build(self.tmp/"two", checkpoint)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with ZipFile(first) as archive:
            self.assertTrue(all(name.startswith(build.FOLDER+"/") and
                                not name.lower().endswith((".pyw", ".sqlite3", ".wav", ".pyc", ".exe",
                                                           ".gguf", ".dll", ".env"))
                                for name in archive.namelist()))
            archive.extractall(self.tmp)
        root = self.tmp/build.FOLDER
        inventory = root/"inventory.json"
        pin = build.sha256(inventory.read_bytes()).hexdigest()
        self.assertEqual(launch.verify(root, pin), json.loads(inventory.read_bytes())["commit"])
        self.assertIn(pin, (root/"launch.py").read_text())
        injected = root/"extra.py"
        injected.write_text("pass")
        with self.assertRaises(ValueError):
            launch.verify(root, pin)
        injected.unlink()
        (root/"panel.py").write_text("pass")
        with self.assertRaises(ValueError):
            launch.verify(root, pin)
        inventory.write_text("{}")
        with self.assertRaises(ValueError):
            launch.verify(root, pin)

    def test_private_working_directory(self):
        primary = self.tmp/"production"
        primary.mkdir()
        old = Path.cwd()
        home = self.tmp/"test-data"
        try:
            with patch.dict(os.environ, HOME=str(primary), MIA_TEST="X", OLLAMA_MODELS=str(primary),
                            HF_TOKEN="not-a-real-credential", PYTHONPATH=str(primary)):
                launch.isolate(home, "abc")
                self.assertEqual(Path.home(), home)
                self.assertEqual(Path.cwd(), home)
                self.assertTrue(Path(os.getenv("TMP")).is_relative_to(home))
                self.assertFalse(set(os.environ) & {"MIA_TEST", "OLLAMA_MODELS", "HF_TOKEN", "PYTHONPATH"})
                launch.isolate(home, "abc")
                with self.assertRaises(ValueError):
                    launch.isolate(home, "other")
        finally:
            os.chdir(old)
        self.assertFalse(list(primary.iterdir()))

    def test_foreign_data_rejected(self):
        home = self.tmp/"test-data"
        home.mkdir()
        with self.assertRaises((OSError, ValueError)):
            launch.isolate(home, "abc")
        (home/"hardware.id").write_text("abc")
        foreign = self.tmp/"owner.db"
        foreign.write_text("private")
        os.link(foreign, home/"linked")
        with self.assertRaises(ValueError):
            launch.isolate(home, "abc")
        self.assertEqual(foreign.read_text(), "private")

    @unittest.skipIf(os.name == "nt", "Link creation can require elevated Windows privileges")
    def test_no_export_or_cache_escape(self):
        foreign = self.tmp/"private"
        foreign.mkdir()
        reports = self.tmp/"reports"
        reports.symlink_to(foreign, target_is_directory=True)
        with self.assertRaises(ValueError):
            Report("f"*40, False).save(reports)
        self.assertFalse(list(foreign.iterdir()))
        home = self.tmp/"home"
        cache = home/".mia"/"speech-models"
        cache.mkdir(parents=True)
        (home/"hardware.id").write_text("abc")
        (foreign/"blobs").mkdir()
        destination = foreign/"blobs"/"x"
        destination.write_text("X")
        (cache/"sample").symlink_to(destination)
        with self.assertRaises(ValueError):
            launch.isolate(home, "abc")

    def test_release_tree_cannot_be_destination(self):
        primary = self.tmp/"existing"
        primary.mkdir()
        (primary/"MIA-VERSION.txt").write_text("0.9.5")
        with self.assertRaisesRegex(ValueError, "outside"):
            launch.verify(primary/build.FOLDER, "")

    def test_report_refuses_private_material(self):
        report = Report("a"*40, False)
        for event, extra in (("turn", {"raw": 0}), ("panel", {"seconds": float("nan")}),
                             ("speaker name", {}), ("turn", {"seconds":"secret"}),
                             ("english", {"exact":{"private": 7}})):
            with self.assertRaises(ValueError):
                report.add(event, **extra)
        report.add("turn", success=True, gpu_layers_observed=None, seconds=2.4)
        row = json.loads(report.save(self.tmp).read_text())["samples"]
        self.assertEqual(len(row), 1)
        self.assertIsNone(row[0]["gpu_layers_observed"])

    def test_reserves_both_windows_counters_and_power(self):
        g = 1024**3
        snapshot = dict(available_ram_bytes=7*g, available_commit_bytes=7*g, ram_bytes=int(9.7*g),
                        battery_percent=61, external_power=False)
        self.assertTrue(gpu_headroom(snapshot))
        for deficit in (dict(available_ram_bytes=int(3.77*g)), dict(available_ram_bytes=int(1.75*g)),
                        dict(available_commit_bytes=5*g), dict(battery_percent=34)):
            self.assertFalse(gpu_headroom(snapshot | deficit))
        for missing in snapshot:
            self.assertIsNone(gpu_headroom(snapshot | {missing: None}))
        self.assertTrue(gpu_headroom(snapshot | dict(external_power=True, available_ram_bytes=6*g,
                                                    available_commit_bytes=6*g, battery_percent=None)))

    def test_memory_refusal_reports_diagnostic_failure_not_transport_error(self):
        from threading import Event
        import panel
        g = 1024**3
        for free, commit in ((1.75, 5), (4, 1.75), (3.77, None)):
            reading = dict(available_ram_bytes=int(free*g), ram_bytes=int(9.7*g),
                           available_commit_bytes=int(commit*g) if commit else None,
                           battery_percent=62, external_power=False)
            report = Report("b"*40, False)
            with patch("panel.observe", return_value=(1, 1)), patch("panel.host_identity", return_value={}), \
                 patch("panel.memory", return_value=reading), patch("mia_rc_native.device_status", return_value=reading), \
                 patch("panel.Path.home", return_value=self.tmp), patch("mia_rc_native.NativeModel._launch") as launch:
                with self.assertRaises(MemoryError):
                    panel.cpu(report, Event(), lambda *_: None, False)
                self.assertTrue(report.data["samples"][-1]["memory_denied"])
                self.assertIs(report.data["samples"][0]["gpu_admitted"], False)
                launch.assert_not_called()

    def test_low_memory_setup_records_an_export_before_any_model_load(self):
        with patch("launch.ROOT", self.tmp), patch("meters.memory", return_value=dict(
                available_ram_bytes=int(1.75*1024**3), available_commit_bytes=4*1024**3)):
            with self.assertRaises(MemoryError):
                launch.guard_setup_memory("c"*40, False)
            measurement, = (self.tmp/"reports").glob("*.json")
            self.assertTrue(json.loads(measurement.read_text())["samples"][0]["memory_denied"])

    def test_mapped_backend_binding(self):
        from meters import backend_identity
        binary = self.tmp/"bin"/"llama-server.exe"
        cpu = binary.parent/"ggml-cpu-zen.dll"
        vulkan = binary.parent/"ggml-vulkan.dll"
        self.assertEqual(backend_identity({binary, cpu}, binary), (True, False, True))
        self.assertEqual(backend_identity({binary, cpu, vulkan}, binary), (True, True, True))
        self.assertEqual(backend_identity({binary, self.tmp/cpu.name}, binary), (True, False, False))
        self.assertEqual(backend_identity({cpu}, binary), (True, False, False))

    def test_loopback_only(self):
        for host in ("127.0.0.1", "::1"):
            launch.offline("socket.connect", (None, (host, 1234)))
        for host in ("example.com", "192.0.2.10", "127.0.0.2"):
            with self.assertRaises(PermissionError):
                launch.offline("socket.connect", (None, (host, 443)))


if __name__ == "__main__":
    unittest.main()
