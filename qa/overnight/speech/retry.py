"""Real microphone-review replay on the frozen and corrected applications."""
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace


def run(root, source, arm):
    import mia_voice as voice
    from mia_desktop_session import DesktopSession
    from qa.rc096.venezuelan_review import asr, digest, offline, review
    from qa.experience.speech import emit
    from pause import clips
    sys.addaudithook(offline)
    assert Path(voice.__file__).parent == source
    base = next(root.glob("models*/snapshots/"+asr.PIN))
    assert digest(base/"model.bin") == asr.SHA
    speech = voice.LocalSpeech()
    speech.model_name = str(base)
    speech.load(download=False)
    emit(kind="setup", arm=arm, voice=digest(Path(voice.__file__)), model=asr.SHA,
         source=os.environ["CONTROL" if arm=="control" else "GITHUB_SHA"],
         job=os.environ["GITHUB_RUN_ID"], threads=voice.recognition_cpu_threads())
    with closing(DesktopSession(Path.home()/"test.db", model=SimpleNamespace(native_rc=True,answer_calls=0),
                                speech=speech, review_first=True)) as session:
        for index,languages,reference,pcm in clips(root):
            if index not in (0,4) and not (index==3 and languages=="es-es"):
                continue
            identity = sha256(pcm.tobytes()).hexdigest()
            if index==4 and languages=="es-es":
                assert identity == "55039e036e900e1eef8f6de246adcff1f957f0e6f3923fd00ae30f9d0514fb57"
            start=perf_counter()
            try:
                result = review(session,pcm,reference,"auto")
            except ValueError as exc:
                if (not str(exc).startswith("Speech was too uncertain.") or session.pending is not None
                        or session.model.answer_calls or session.pipeline_timings["repair_attempts"]):
                    raise
                result = dict(listen_ms=1000*(perf_counter()-start), errors=len(asr.words(reference)),
                              draft="", recognition_failed=True, pending_review=False, failure=str(exc))
                session.discard()
            emit(kind="review", id=index, languages=languages, reference=reference, words=len(asr.words(reference)),
                 pcm_sha256=identity, frames=len(pcm), **result)


if __name__=="__main__":
    root = Path(sys.argv[1]).resolve()
    arm = sys.argv[2]
    source = root/"control" if arm=="control" else Path(os.environ["GITHUB_WORKSPACE"])
    sys.path[:0] = [str(source), str(Path(__file__).resolve().parent)]
    with TemporaryDirectory(dir=root) as tmp:
        os.environ["HOME"]=tmp
        os.chdir(source)
        run(root, source, arm)
