import threading
import unittest

from mia_stream_speech import EarlySpeech, early_group

PREFIX = ("The trail starts near the library and follows the shaded path "
          "along the river until the first crossing.")
TAIL = " Keep to the marked path and bring water."


class EarlySpeechTests(unittest.TestCase):
    def test_early_speech_uses_one_suitable_boundary(self):
        self.assertEqual(early_group(PREFIX + TAIL), PREFIX)
        self.assertIsNone(early_group(PREFIX))
        self.assertIsNone(early_group("``` " + PREFIX + TAIL))
        self.assertIsNone(early_group(" ".join(["walking"] * 16) + " Dr. Rivera is here"))
        self.assertIsNone(early_group("A short sentence. Another one."))
        self.assertIsNone(early_group("1. " + PREFIX + TAIL))

    def test_one_prefix_runs_before_final_text_and_is_never_replayed(self):
        stop, speaking, release = threading.Event(), threading.Event(), threading.Event()
        played=[]
        def speak(text, language, on_ready):
            played.append((text,language))
            on_ready()
            return release.wait(2)
        speech=EarlySpeech(stop,speak,speaking.set,lambda:None)
        try:
            speech.offer(PREFIX+" Keep", "en")
            self.assertTrue(speaking.wait(1))
            speech.offer(PREFIX+TAIL,"en")
        finally:
            release.set()
        self.assertEqual(speech.remainder(PREFIX+TAIL,"en"),("rest",TAIL.strip()))
        self.assertEqual(played,[(PREFIX,"en")])
        self.assertEqual(speech.remainder(PREFIX+TAIL,"es"),("uncertain",""))

    def test_failure_before_playback_allows_whole_reply_after_completion(self):
        speech=EarlySpeech(threading.Event(),lambda *_:None,lambda:None,lambda:None)
        speech.offer(PREFIX+TAIL,"en")
        self.assertEqual(speech.remainder(PREFIX+TAIL,"en"),("whole",PREFIX+TAIL))

    def test_stop_and_uncertain_playback_never_fall_back(self):
        stop = threading.Event()
        speech=EarlySpeech(stop,lambda *_:False,lambda:None,lambda:None)
        speech.offer(PREFIX+TAIL,"en")
        self.assertEqual(speech.remainder(PREFIX+TAIL,"en"),("uncertain",""))
        stop.set()
        self.assertEqual(speech.remainder(PREFIX+TAIL,"en"),("stopped",""))
