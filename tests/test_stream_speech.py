import threading
import unittest

from mia_stream_speech import SpeechPreparation, early_group, overlap_allowed

PREFIX = ("The trail starts near the library and follows the shaded path "
          "along the river until the first crossing.")
TAIL = " Keep to the marked path and bring water."


class SpeechPreparationTests(unittest.TestCase):
    def test_early_speech_uses_one_suitable_boundary(self):
        self.assertEqual(early_group(PREFIX + TAIL), PREFIX)
        self.assertIsNone(early_group(PREFIX))
        self.assertIsNone(early_group("``` " + PREFIX + TAIL))
        self.assertIsNone(early_group(" ".join(["walking"] * 16) + " Dr. Rivera is here"))
        self.assertIsNone(early_group(" ".join(["walking"] * 16) + " U.S. history"))
        self.assertIsNone(early_group("A short sentence. Another one."))
        self.assertIsNone(early_group("1. " + PREFIX + TAIL))

    def test_overlap_requires_known_power_and_memory_headroom(self):
        threshold = 6 * 1024**3
        for power, ram, expected in (
            (True, threshold, True), (True, threshold - 1, False),
            (True, None, False), (False, threshold * 2, False), (None, threshold, False),
        ):
            with self.subTest(power=power, ram=ram):
                self.assertEqual(overlap_allowed({"external_power": power, "available_ram_bytes": ram}), expected)

    def test_only_a_complete_matching_final_prefix_can_be_used(self):
        finished = threading.Event()
        def prepare(text, language, cancelled):
            self.assertEqual((text, language), (PREFIX, "en"))
            self.assertFalse(cancelled())
            finished.set()
            return "prepared audio"

        speech = SpeechPreparation(PREFIX, "en", prepare, threading.Event())
        self.assertTrue(finished.wait(2))
        self.assertEqual(speech.finish(), "prepared audio")
        self.assertIsNotNone(speech.ready_at)
        self.assertEqual(speech.remainder(PREFIX + TAIL, "en"), TAIL.strip())
        self.assertEqual(speech.remainder(PREFIX, "en"), "")
        self.assertIsNone(speech.remainder(PREFIX + TAIL, "es"))
        self.assertIsNone(speech.remainder(PREFIX + TAIL.lstrip(), "en"))
        self.assertIsNone(speech.remainder(PREFIX + "\n1. Bring water.", "en"))
        self.assertIsNone(speech.remainder("The model is unavailable.", "en"))

    def test_failed_or_cancelled_preparation_cannot_produce_playable_audio(self):
        def fail(*_):
            raise RuntimeError("No voice renderer")
        stop = threading.Event()
        speech = SpeechPreparation(PREFIX, "en", fail, stop)
        self.assertIsNone(speech.finish())
        self.assertIsNone(speech.ready_at)
        speech = SpeechPreparation(PREFIX, "en", lambda *_: "audio", stop)
        self.assertIsNone(speech.finish(discard=True))
        self.assertFalse(stop.is_set())  # A discarded draft leaves the final fallback eligible.
        speech = SpeechPreparation(PREFIX, "en", lambda *_: "audio", stop)
        stop.set()
        self.assertIsNone(speech.finish())

class BatteryOverlapTests(unittest.TestCase):
    def test_battery_trial_requires_verified_owned_vulkan_and_threads(self):
        from mia_stream_speech import battery_overlap_allowed
        status={"external_power":False,"available_ram_bytes":6*1024**3,"battery_percent":40}
        host={"device":"ASUS ROG Xbox Ally (2025, Z2 A)"}
        report={"runtime_verified_owned":True,"resident_models_count":1,"backend":"vulkan",
                "radeon_vulkan_discovered":True,"runner_threads":4,
                "allocation":{"placement":"hybrid","gpu_bytes":1000}}
        opts={"num_gpu":16,"num_thread":4}
        self.assertTrue(battery_overlap_allowed(status,host,report,opts))
        for changed in ({"external_power":None},{"battery_percent":39},{"battery_percent":None},
                        {"available_ram_bytes":6*1024**3-1}):
            self.assertFalse(battery_overlap_allowed(dict(status,**changed),host,report,opts))
        for changed in ({"runtime_verified_owned":False},{"resident_models_count":2},
                        {"backend":"cpu"},{"radeon_vulkan_discovered":False},{"runner_threads":None},
                        {"runner_threads":8},{"allocation":{"placement":"hybrid","gpu_bytes":0}}):
            self.assertFalse(battery_overlap_allowed(status,host,dict(report,**changed),opts))
        for changed in ({"num_thread":8},{"num_thread":None},{"num_gpu":0}):
            self.assertFalse(battery_overlap_allowed(status,host,report,dict(opts,**changed)))
        self.assertFalse(battery_overlap_allowed(status,{"device":"unknown"},report,opts))
