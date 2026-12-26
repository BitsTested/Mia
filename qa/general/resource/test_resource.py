"""Small policy, boundary and timing tests. No downloads or engine required."""
import unittest

from qa.general.resource import admission, meter, report


class ResourceTest(unittest.TestCase):
    def test_old_windows_counters_offline(self):
        rows = list(admission.snapshots())
        self.assertEqual([r["fresh"] for r in rows], [True, False, False, False, False])
        self.assertEqual([r["resident"] for r in rows], [True, True, True, False, False])

    def test_host_and_cgroup_are_independent_bounds(self):
        for key in ("host_free", "group_free"):
            high = dict(host_free=9 * meter.GIB, group_free=9 * meter.GIB)
            for gib in (0.8, 1.8, 4.6, 7.0):
                with self.assertRaises(MemoryError):
                    meter.require(high | {key: int(gib * meter.GIB) - 1}, gib)
                meter.require(high | {key: int(gib * meter.GIB) + 1}, gib)
            del high[key]
            with self.assertRaises(KeyError):
                meter.require(high, 1.8)

    def test_cpu_units_and_reverse_clock(self):
        bounds = dict(start=dict(t=5, cpu_us=100, throttled_us=0),
                      end=dict(t=7, cpu_us=7000100, throttled_us=125000))
        self.assertEqual(report.phase_deltas(bounds),
                         dict(wall_s=2, cpu_s=7, mean_busy_cpus=3.5, throttle_s=0.125))
        with self.assertRaises(AssertionError):
            report.phase_deltas(dict(start=bounds["end"], end=bounds["start"]))

    def test_only_exact_pci_probe_warning_at_expected_line(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory

        warning = (b'\x1b[0;93m2026-12-26 03:44:48.869843360 '
                   b'[W:onnxruntime:Default, device_discovery.cc:95 GetPciBusId] '
                   b'Skipping pci_bus_id for PCI path at "/sys/devices/LNXSYSTM:00/LNXSYBUS:00/ACPI0004:00/MSFT1000:00/'
                   b'00000000-0000-0000-0000-000000000000" because filename "00000000-0000-0000-0000-000000000000" '
                   b'did not match expected pattern of [0-9a-f]+:[0-9a-f]+:[0-9a-f]+[.][0-9a-f]+\x1b[m')
        with TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            prefix = b'{"stage":"limits"}\n{"stage":"setup"}\n'
            suffix = b'{"stage":"turn"}\n'
            path.write_bytes(prefix + suffix)
            clean, no_warnings = report.read_log(path)
            self.assertEqual(no_warnings, [])
            path.write_bytes(prefix + warning + b"\n" + suffix)
            observed, warnings = report.read_log(path)
            self.assertEqual(observed, clean)
            self.assertEqual([w["line"] for w in warnings], [3])
            for bad in (warning + b" additional output", warning + b"\n" + warning, b"{",
                        warning.replace(b"GetPciBusId", b"Other"), warning + b"\n{",
                        warning.replace(b"0000", b"1111", 1), suffix + warning):
                path.write_bytes(prefix + bad + b"\n" + suffix)
                with self.assertRaises(json.JSONDecodeError):
                    report.read_log(path)
