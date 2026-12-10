import threading
import unittest
from unittest.mock import patch
from mia_voice import capture_input, recording_tone

class Stream:
    def __init__(self,events,stop=None,overflow=False):
        self.events=events
        self.stop_event=stop
        self.overflow=overflow
        self.reads=0
    def start(self): self.events.append("start")
    def read(self,n):
        self.events.append(("read",n))
        self.reads+=1
        if self.stop_event and self.reads==3:
            self.stop_event.set()
        return [0]*n,self.overflow
    def stop(self): self.events.append("stop")
    def close(self): self.events.append("close")

class RecordingTests(unittest.TestCase):
    def test_tone_before_capture_and_countdown_matches_samples(self):
        events=[]
        chunks=capture_input(Stream(events),10,3,events.append,cue=lambda:events.append("tone"))
        self.assertEqual(events[:4],["Get ready — recording starts after the tone.","tone","start","Listening — speak now · 3s"])
        self.assertEqual(sum(map(len,chunks)),30)
        self.assertEqual([e for e in events if isinstance(e,str) and e.startswith("Listening")],
                         [f"Listening — speak now · {i}s" for i in (3,2,1)])
        self.assertEqual(events[-3:],["stop","close","Recording complete."])
    def test_done_stops_without_waiting_for_maximum(self):
        events=[]
        stop=threading.Event()
        chunks=capture_input(Stream(events,stop),10,20,events.append,stop,cue=lambda:None)
        self.assertEqual(sum(map(len,chunks)),6)
        self.assertEqual(events[-3:],["stop","close","Recording complete."])
    def test_overflow_closes_stream(self):
        events=[]
        with self.assertRaises(ValueError):
            capture_input(Stream(events,overflow=True),10,20,events.append,cue=lambda:None)
        self.assertEqual(events[-2:],["stop","close"])
    def test_cancellation_before_capture_never_starts_device(self):
        events=[]
        stop=threading.Event()
        stop.set()
        self.assertEqual(capture_input(Stream(events),10,20,events.append,stop,cue=lambda:events.append("tone")),[])
        self.assertEqual(events,["close"])
