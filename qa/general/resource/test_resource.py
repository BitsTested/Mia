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
