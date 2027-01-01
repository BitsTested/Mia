"""Separate post hoc check of noisy greeting #33 and #36 with returned segment temperatures."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from paired import PRIOR, WideBeam, lab, ve, samples, pair_order, HERE
from repeat import observe


def run(cache, audio, trial, output):
    sys.addaudithook(ve.offline)
    header, *rows = map(json.loads, trial.read_text(encoding="utf8").splitlines())
    assert len(rows) == 144 and ve.digest(HERE/"paired.py") == header["code"]["paired.py"]
    path = next(cache.glob("models*/snapshots/" + lab.PIN))
    assert ve.digest(path/"model.bin") == lab.SHA == header["model"]
    _, *previous = map(json.loads, (PRIOR/"recognition.jsonl").read_text(encoding="utf8").splitlines())
    clips = list(samples(audio, {(r["id"], r["mode"]): r for r in previous}))
    model = lab.WhisperModel(str(path), device="cpu", compute_type="int8",
                             cpu_threads=header["cpu_threads"], local_files_only=True)
    with output.open("x", encoding="utf8") as out:
        meta = dict(script_sha256=ve.digest(Path(__file__)), observer_sha256=ve.digest(HERE/"repeat.py"),
                    trial_sha256=ve.digest(trial), model=lab.SHA, threads=header["cpu_threads"])
        print(json.dumps(meta), file=out, flush=True)
        for i in (33, 36):
            explicit, _, text, pcm, _ = clips[i-1]
            digest = sha256(pcm.tobytes()).hexdigest()
            for mode, width in reversed(list(pair_order(i, explicit))):
                old = next(r for r in rows if (r["id"],r["mode"],r["width"]) == (i,mode,width))
                assert old["reference"] == text and old["pcm_sha256"] == digest
                speech = observe(lab.LocalSpeech if width == 5 else WideBeam)
                speech.model = model
                speech.observed = []
                backend = lab.NoInference()
                backend.native_rc = True
                with TemporaryDirectory() as home, closing(lab.DesktopSession(
                        Path(home)/"qa.sqlite3", model=backend, speech=speech, review_first=True)) as s:
                    if mode != "en":
                        s.configure(mode, False, None)
                    r = lab.review(s, text, pcm)
                    assert s.preferences() == header["preferences"][mode]
                assert digest == sha256(pcm.tobytes()).hexdigest()
                assert r.get("original", "") == r["suggestion"]
                row = dict(id=i, reference=text, pcm_sha256=digest, mode=mode, width=width,
                           original=r.get("original"), retry=r.get("retry"), rejected=r["unavailable"],
                           same_as_trial=r["suggestion"] == old["suggestion"], segments=speech.observed)
                print(json.dumps(row, allow_nan=False), file=out, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O for pairing checks")
    run(*map(Path, sys.argv[1:]))
