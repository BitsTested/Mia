"""Controlled local speech comparisons. No microphone, network or playback."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ['HF_HUB_OFFLINE'] = '1'


def review(cache, output):
    from qa.rc096 import recognition as test
    sys.addaudithook(test.local)
    model_dir = next(cache.glob("models*/snapshots/" + test.PIN))
    if sha256((model_dir/"model.bin").read_bytes()).hexdigest() != test.SHA:
        raise ValueError("ASR asset mismatch")
    start = perf_counter()
    model = test.WhisperModel(str(model_dir), device="cpu", compute_type="int8",
                              cpu_threads=1, local_files_only=True)
    load_s = perf_counter() - start
    with ExitStack() as stack:
        out = stack.enter_context(output.open("x", encoding="utf8"))
        print(json.dumps(dict(model_sha256=test.SHA, threads=1, init_s=load_s,
                              kind="synthetic PCM, review only", versions={name:test.version(name)
                              for name in ("numpy", "faster-whisper", "ctranslate2", "espeakng-loader")})),
              file=out, flush=True)
        sessions = {}
        for language in ("en", "auto", "es"):
            home = Path(stack.enter_context(TemporaryDirectory()))
            speech = test.LocalSpeech()
            speech.model = model
            backend = test.NoInference()
            backend.native_rc = True
            session = test.DesktopSession(home/"test.db", model=backend, speech=speech, review_first=True)
            stack.callback(session.close)
            if language != "en":
                session.configure(language, False, None)
            if session.preferences()["language"] != language:
                raise AssertionError("Unexpected recognition setting")
            sessions[language] = session
        bank = [(lang, kind, text, test.synth(text, lang, 150)) for lang, kind, text in (
            ("en-us", "greeting", "Hi."), ("en-us", "greeting", "Hey."),
            ("en-us", "greeting", "Hello."), ("en-us", "greeting", "Hey Mia."),
            ("en-us", "greeting", "Hi, how are you doing?"),
            ("en-us", "casual", "How are you doing today?"),
            ("en-us", "negation", "Please don't cancel the ride."),
            ("en-us", "quantity", "Leave fifteen small cups and fifty plates."),
            ("en-us", "name", "Did Alex see Maria this morning?"),
            ("es-419", "greeting", "¿Cómo te va esta mañana?"),
            ("es-419", "negation", "No toques esa puerta."),
            ("es-419", "quantity", "Hay trece vasos y treinta platos."),
            ("es-419", "name", "¿Quién le entregó la nota a Diana?"))]
        bank += [item for item in test.cases()
                 if item[1] in ("noise_only", "silence", "mixed", "noise", "clipped")]
        for i, (source, kind, reference, pcm) in enumerate(bank, 1):
            digest = sha256(pcm.tobytes()).hexdigest()
            order = ("en", "auto", "es") if source == "es-419" else ("en", "auto")
            for mode in order if i % 2 else reversed(order):
                row = test.review(sessions[mode], reference, pcm)
                if digest != sha256(pcm.tobytes()).hexdigest():
                    raise AssertionError("Audio modified between conditions")
                row.update(id=i, group=kind, reference=reference, source=source, mode=mode,
                           words=len(test.words(reference)), pcm_sha256=digest)
                print(json.dumps(row, ensure_ascii=False), file=out, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('whisper', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    review(args.whisper, args.output)
