"""One-factor recognition checks with automatic or explicitly chosen language.

Do not use the reference to decode. Nothing is confirmed or sent to a language model.
"""
from contextlib import closing, nullcontext
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch

from qa.experience.speech import CLIPS, SOURCES, emit
from qa.rc096.venezuelan_review import IDS, SOURCE, asr, digest, offline, review

MORE = [
    ("en-us", "Hi, Mia.", 130),
    ("en-us", "Please switch to Spanish.", 155),
    ("en-us", "Can we switch back to English?", 181),
    ("en-us", "Hey, how are you?", 195),
    ("en-us", "Don't book a ticket for Maya.", 158),
    ("en-us", "No, Marisol didn't call Ben.", 175),
    ("en-us", "I said fourteen, not forty.", 165),
    ("en-us", "Check the green one first.", 162),
    ("en-us", "It's six fifteen, not six fifty.", 176),
    ("en-us", "What did I ask you a minute ago?", 162),
    ("en-us", "How was your morning?", 180),
    ("en-us", "I only need two of those, thanks.", 145),
    ("es-419", "Hola, buenos días.", 150),
    ("es-419", "¿Puedes hablar en inglés?", 178),
    ("es-419", "No tengo los boletos.", 155),
    ("es-419", "Son catorce, no cuarenta.", 172),
    ("es-419", "La reunión es mañana a las seis.", 174),
    ("es-419", "No, yo no dije eso.", 164),
    ("es-419", "¿Cuánto tiempo nos queda?", 190),
    ("es-419", "¿Qué me aconsejas?", 160),
    ("es-419", "Tengo un mensaje para Adriana.", 164),
    ("es-419", "Hoy no, prefiero el jueves.", 178),
]


def signals(root):
    import numpy as np
    from qa.cognitive.pipeline import synth
    for i,(locale,text,speed) in enumerate(CLIPS+MORE):
        pcm = synth(text,locale,speed)
        db = 20 if i in (5,13) else 12 if i in (19,23,33,37) else None
        if db:
            rng=np.random.default_rng(924+i)
            pcm=pcm+rng.normal(0,np.sqrt(np.mean(pcm**2))/10**(db/20),len(pcm)).astype('f')
        yield dict(id=i+1,ref=text,locale=locale,speed=speed,noise_db=db),pcm
    yield dict(id="silence",ref="",locale="en-us"),np.zeros(32000,dtype="f")
    yield dict(id="noise",ref="",locale="en-us"),np.random.default_rng(611).normal(0,.01,32000).astype("f")
    library=root/"private"
    if (library/"texts.json").exists():
        refs=json.loads((library/"texts.json").read_bytes())
        for clip in IDS:
            pcm=asr.read_signal(library/(clip+".wav"))
            yield dict(id=clip,ref=refs[clip],locale="es-VE",noise_db=None),pcm


def run(root,mode):
    import mia_voice as v
    from mia_desktop_session import DesktopSession
    from faster_whisper import WhisperModel
    sys.addaudithook(offline)
    base=next(root.glob("models*/snapshots/"+asr.PIN))
    assert digest(base/"model.bin") == asr.SHA
    speech=v.LocalSpeech()
    threads=v.recognition_cpu_threads()
    speech.model=WhisperModel(str(base),cpu_threads=threads,compute_type="int8",device="cpu",
                              local_files_only=True)
    emit(stage="setup",job=os.environ["GITHUB_RUN_ID"],head=os.environ["GITHUB_SHA"],
         control=SOURCES["096"],recognition_sha256=digest(Path(v.__file__)),threads=threads,
         mode=mode,source=SOURCE if (root/"private"/"texts.json").exists() else None,
         asr_sha256=asr.SHA,versions={p:version(p) for p in ("faster-whisper","ctranslate2","numpy")})
    original=speech._segments
    def deterministic(model,pcm,language,**kw):
        return original(model,pcm,language,deterministic=True)
    variants={"control":nullcontext,
              "raw_onset":lambda:patch.object(v,"_prepare_onset",lambda pcm:pcm),
              "zero_temp":lambda:patch.object(speech,"_segments",deterministic)}
    with TemporaryDirectory(dir=root) as tmp, closing(DesktopSession(
            Path(tmp)/"profile.db",model=SimpleNamespace(native_rc=True,answer_calls=0),
            speech=speech,review_first=True)) as session:
        for i,(row,pcm) in enumerate(signals(root)):
            language="auto" if mode=="auto" else row["locale"][:2]
            padding=len(v._prepare_onset(pcm))-len(pcm)
            row.update(sha256=sha256(pcm.tobytes()).hexdigest(),pad_ms=padding/16,
                       language=language,words=len(asr.words(row["ref"])))
            names=list(variants)
            if not padding:
                names.remove("raw_onset")  # Same PCM. No duplicated no-op trial.
            order=names[i%len(names):]+names[:i%len(names)]
            for name in order:
                with variants[name]():
                    started=perf_counter()
                    try:
                        row[name]=review(session,pcm,row["ref"],language)
                    except ValueError as exc:
                        # The older SLR75 harness predates the application's
                        # explicit abstention on a very uncertain forced retry.
                        if (not str(exc).startswith("Speech was too uncertain.")
                                or session.pending is not None or session.model.answer_calls
                                or session.pipeline_timings["repair_attempts"]):
                            raise
                        row[name]=dict(mode=language,listen_ms=round(1000*(perf_counter()-started),3),
                                       recognition_failed=True,pending_review=False,draft="",original="",
                                       language=None,retry=True,errors=row["words"],failure=str(exc))
                        session.discard()
            emit(stage="review",**row,order=order,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=="__main__":
    root=Path(sys.argv[1]).resolve()
    if sys.argv[2]=="download":
        from qa.selection.spoken import ASR, PIN, get
        base=root/"models--Systran--faster-whisper-base"/"snapshots"/PIN
        base.mkdir(parents=True)
        for name,wanted in ASR.items():
            get(f"https://huggingface.co/Systran/faster-whisper-base/resolve/{PIN}/{name}",base/name)
            assert digest(base/name)==wanted
    else:
        run(root,sys.argv[2])
