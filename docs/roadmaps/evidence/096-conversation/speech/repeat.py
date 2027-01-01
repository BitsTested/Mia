"""Post hoc repeat of an exposed number correction, recording returned segment temperatures."""
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from paired import WideBeam, lab, ve, recognition_cpu_threads, bank, pair_order, HERE


def observe(base):
    class Trace(base):
        def _segments(self, backend, audio, language, *, deterministic):
            stream, info = super()._segments(backend, audio, language, deterministic=deterministic)

            def monitored():
                for segment in stream:
                    self.observed.append(dict(text=segment.text, temperature=segment.temperature,
                                              logprob=segment.avg_logprob))
                    yield segment

            return monitored(), info

    return Trace()


def run(cache, trial, output):
    sys.addaudithook(ve.offline)
    header, *rows = map(json.loads, trial.read_text(encoding="utf8").splitlines())
    assert len(rows) == 144 and ve.digest(HERE/"paired.py") == header["code"]["paired.py"]
    path = next(cache.glob("models*/snapshots/" + lab.PIN))
    assert ve.digest(path/"model.bin") == lab.SHA == header["model"]
    assert recognition_cpu_threads() == header["cpu_threads"]
    # Only the first thirteen synthetic clips are needed. Stop before the file-backed recordings.
    source = bank(None)
    for _ in range(13):
        explicit, _, text, pcm, _ = next(source)
    digest = sha256(pcm.tobytes()).hexdigest()
    originals = {(r["mode"], r["width"]): r for r in rows if r["id"] == 13}
    assert len(originals) == 4
    assert all(r["pcm_sha256"] == digest and r["reference"] == text for r in originals.values())
    model = lab.WhisperModel(str(path), device="cpu", compute_type="int8",
                             cpu_threads=header["cpu_threads"], local_files_only=True)
    with ExitStack() as stack:
        out = stack.enter_context(output.open("x", encoding="utf8"))
        meta = dict(script_sha256=ve.digest(Path(__file__)), trial_sha256=ve.digest(trial), id=13,
                    reference=text, pcm_sha256=digest, model=lab.SHA, threads=header["cpu_threads"])
        print(json.dumps(meta), file=out, flush=True)
        for repeat in (1, 2):
            for mode, width in pair_order(repeat, explicit):
                with TemporaryDirectory() as home:
                    speech = observe(lab.LocalSpeech if width == 5 else WideBeam)
                    speech.model = model
                    speech.observed = []
                    backend = lab.NoInference()
                    backend.native_rc = True
                    s = lab.DesktopSession(Path(home)/"qa.sqlite3", model=backend, speech=speech,
                                           review_first=True)
                    try:
                        if mode != "en":
                            s.configure(mode, False, None)
                        assert s.preferences() == header["preferences"][mode]
                        r = lab.review(s, text, pcm)
                        assert s.preferences() == header["preferences"][mode]
                    finally:
                        s.close()
                assert digest == sha256(pcm.tobytes()).hexdigest()
                assert r.get("original", "") == r["suggestion"]
                row = dict(repeat=repeat, mode=mode, width=width, original=r.get("original"),
                           same_as_trial=r["suggestion"] == originals[mode, width]["suggestion"],
                           rejected=r["unavailable"], errors=r["errors"], segments=speech.observed)
                print(json.dumps(row, allow_nan=False), file=out, flush=True)
                print(repeat, mode, width, row["same_as_trial"], flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O for pairing checks")
    run(*map(Path, sys.argv[1:]))
