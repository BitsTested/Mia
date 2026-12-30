"""Offline review-only comparison with one change to recognition, beam size."""
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parents[1] / "096-qualification" / "speech"
sys.path.insert(0, str(PRIOR))
from recognition_probe import EN, bank, lab, ve
from mia_voice import recognition_cpu_threads


class WideBeam(lab.LocalSpeech):
    @staticmethod
    def _segments(backend, audio, language, *, deterministic):
        def transcribe(pcm, **kwargs):
            assert kwargs["beam_size"] == 5
            assert not kwargs.get("initial_prompt") and not kwargs.get("hotwords")
            return backend.transcribe(pcm, **(kwargs | {"beam_size": 8}))

        return lab.LocalSpeech._segments(SimpleNamespace(transcribe=transcribe), audio, language,
                                         deterministic=deterministic)


def samples(audio, history):
    for i, item in enumerate(bank(audio), 1):
        mode, group, text, pcm, source = item
        prior = history[i, mode]
        assert prior["pcm_sha256"] == sha256(pcm.tobytes()).hexdigest()
        assert prior["reference"] == text and prior["group"] == group
        yield item
    rng = lab.np.random.default_rng(126)
    for text in (EN[0], EN[10]):
        for speed in (135, 205):
            yield "en", f"en_{speed}", text, lab.synth(text, "en-us", speed), None
        pcm = lab.synth(text, "en-us", 164)
        z = rng.normal(size=len(pcm))
        scale = lab.np.sqrt(lab.np.mean(pcm**2) / lab.np.mean(z**2)) * 10**(-6/20)
        noisy = lab.np.clip(pcm + scale*z, -1, 1).astype("f")
        yield "en", "en_6db", text, noisy, None


def pair_order(i, explicit):
    modes = (explicit, "auto") if i % 2 else ("auto", explicit)
    for mode in modes:
        control_first = (i % 4 < 2) == (mode == explicit)
        for width in ((5, 8) if control_first else (8, 5)):
            yield mode, width


def run(cache, audio, output):
    sys.addaudithook(ve.offline)
    snapshot = next(cache.glob("models*/snapshots/" + lab.PIN))
    prior = PRIOR / "recognition.jsonl"
    header, *rows = map(json.loads, prior.read_text(encoding="utf8").splitlines())
    assert ve.digest(snapshot/"model.bin") == lab.SHA == header["model"]
    stimuli = list(samples(audio, {(r["id"], r["mode"]): r for r in rows}))
    assert len(stimuli) == 36
    threads = recognition_cpu_threads()
    started = perf_counter()
    model = lab.WhisperModel(str(snapshot), device="cpu", compute_type="int8", cpu_threads=threads,
                             local_files_only=True)
    load = perf_counter() - started
    files = [Path(__file__), PRIOR / "recognition_probe.py", Path(lab.__file__), Path(ve.__file__),
             Path("qa/cognitive/pipeline.py"), Path("qa/1ef7/asr.py"), Path("mia_desktop_session.py"),
             Path("mia_voice.py")]
    with ExitStack() as stack:
        out = stack.enter_context(output.open("x", encoding="utf8"))
        sessions = {}
        settings = {}
        for mode in ("en", "auto", "es"):
            for width, cls in ((5, lab.LocalSpeech), (8, WideBeam)):
                temp = stack.enter_context(TemporaryDirectory())
                speech = cls()
                speech.model = model
                backend = lab.NoInference()
                backend.native_rc = True
                s = lab.DesktopSession(Path(temp)/"qa.sqlite3", model=backend, speech=speech,
                                       review_first=True)
                stack.callback(s.close)
                assert s.preferences()["language"] == "en"
                if mode != "en":
                    s.configure(mode, False, None)
                assert s.preferences()["language"] == mode
                assert settings.setdefault(mode, s.preferences()) == s.preferences()
                sessions[mode, width] = s
        meta = dict(prior_sha256=ve.digest(prior), code={p.name: ve.digest(p) for p in files},
                    versions={k: lab.version(k) for k in header["versions"]}, python=sys.version,
                    model=lab.SHA, pin=lab.PIN, load_s=load, cpu_threads=threads, preferences=settings,
                    corpus=ve.SOURCE, changes=header["changes"], beam_sizes=[5, 8])
        print(json.dumps(meta, ensure_ascii=False), file=out, flush=True)
        for i, (explicit, group, text, pcm, src) in enumerate(stimuli, 1):
            digest = sha256(pcm.tobytes()).hexdigest()
            for position, (mode, width) in enumerate(pair_order(i, explicit)):
                session = sessions[mode, width]
                r = lab.review(session, text, pcm)
                assert sha256(pcm.tobytes()).hexdigest() == digest
                assert session.preferences() == settings[mode]
                assert r["suggestion"] == r.get("original", "")
                if r["unavailable"]:
                    assert r["unavailable"].startswith("No supported speech recognized")
                r.update(id=i, mode=mode, width=width, position=position, group=group, reference=text,
                         source=src, pcm_sha256=digest, pcm_s=len(pcm)/16000, words=len(lab.words(text)),
                         driver_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
                print(json.dumps(r, ensure_ascii=False, allow_nan=False), file=out, flush=True)
                print(i, mode, width, r["errors"], round(r["seconds"], 3), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O for pairing and review checks")
    run(*map(Path, sys.argv[1:]))
