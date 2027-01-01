"""Repeated, offline speech review. Replace the sound card, keep actual ASR.

Uses existing verified Claude assets, espeak-ng, and a cached Whisper base.
No physical playback, voice cloning, online requests or transcript submission.
"""
import argparse
from contextlib import closing
import io
import json
from math import gcd
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
import wave


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "voices", "whisper", "output"):
        cli.add_argument(arg, type=Path)
    a = cli.parse_args()
    sys.path.insert(0, str(a.source.resolve()))
    import numpy as np
    from scipy.signal import resample_poly
    import evaluate_voice as ev
    import mia_voice as v
    import mia_neural_voice as voice
    from mia_desktop_session import DesktopSession

    sys.addaudithook(ev.reject_network)
    voice.BASE = a.voices
    v.MODEL_CACHE = a.whisper
    assert all(voice.asset_matches(a.voices / name, name) for name, _ in voice.ASSETS["Claude"])
    reports = dict(scope="synthetic 48 kHz InputStream, no physical cues or I/O, no inference",
                   voice="Claude es_MX regional and synthetic espeak-ng en-us", rows=[], streams=0, closes=0)

    class Device:
        def __init__(self, samplerate, channels, dtype, device):
            assert samplerate == 48000 and channels == 1 and dtype == 'float32'
            self.pos = 0
            self.on = False
            reports["streams"] += 1

        def start(self):
            self.on = True

        def read(self, size):
            assert self.on
            frame = audio[self.pos:self.pos+size]
            self.pos += size
            if self.pos >= len(audio):
                stop.set()
            return np.pad(frame, (0, size-len(frame)))[:, None], False

        def stop(self):
            self.on = False

        def close(self):
            assert not self.on
            reports["closes"] += 1

    def fake_cues(*args, **kwargs):
        return original(*args, cue=lambda: None, done_cue=lambda: None, **kwargs)

    original = v.capture_input
    mic = SimpleNamespace(query_devices=lambda *_: dict(default_samplerate=48000), InputStream=Device)
    stop = threading.Event()
    with tempfile.TemporaryDirectory() as home, patch.dict(sys.modules, sounddevice=mic), \
            patch.object(v, "capture_input", fake_cues), closing(DesktopSession(
                Path(home)/"voice.db", model=object(), speech=v.LocalSpeech(), review_first=True)) as ui:
        ui.configure("auto", False, None)
        started = time.perf_counter()
        voices = {"Claude": voice.load_engine("Claude")}
        reports["voice_init_ms"] = round(1000 * (time.perf_counter()-started),3)
        data = []
        for language, text in [
            ("es", "Hola, buenos días."), ("en", "Is that the right train?"),
            ("es", "¿Me prestas tu cuaderno?"), ("en", "I will be there at six."),
            ("es", "No cambies la fecha del viaje."), ("en", "Please do not send the note."),
            ("es", "Nos vemos el cinco de mayo a las dos."), ("es", "El jardín azul tiene tres flores."),
        ]:
            duration = None
            if language == "es":
                started = time.perf_counter()
                pcm = voice.synthesize(text, "Claude", "es", voices, regional=True)
                duration = round((time.perf_counter() - started)*1000,3)
                with wave.open(io.BytesIO(pcm), 'rb') as w:
                    assert w.getnchannels() == 1 and w.getsampwidth() == 2
                    rate = w.getframerate()
                    raw = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32)/32768
            else:
                raw, rate = ev.sample(Path(home)/"input.wav", "en-us", text), 16000
            div = gcd(48000, rate)
            data.append((text, language, resample_poly(raw,48000//div,rate//div).astype(np.float32), duration))
        rng = np.random.default_rng(427)
        for lead, noise in [(0,0),(.32,0),(.32,.013)]:
            for text, language, raw, duration in data:
                audio = np.pad(raw, (int(lead*48000), 9600))
                if noise:
                    audio += rng.normal(0,noise,len(audio)).astype(np.float32)
                stop.clear()
                heard = ui.listen(lambda *_: None, stop)
                timing = ui.pipeline_timings
                reports["rows"].append(dict(language=language, reference=text, observed=heard["suggestion"],
                    detected=heard["language"], retry=heard["recognition_retry"], seconds=len(raw)/48000,
                    lead_s=lead, noise_sd=noise, synthesis_ms=duration, model_load_ms=timing["asr_init_ms"],
                    preprocess_ms=timing["audio_preprocess_ms"], asr_ms=timing["asr_total_ms"],
                    review_ms=timing["review_backend_ready_ms"]))
                ui.discard()
                assert ui.pending is None and not ui.mind.session_turns
                a.output.write_text(json.dumps(reports, ensure_ascii=False,indent=2)+"\n")
        assert reports['streams'] == reports['closes'] == len(reports['rows'])


if __name__ == "__main__":
    main()
