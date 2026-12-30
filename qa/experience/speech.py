"""Offline synthetic speech controls. Use one checkout and one engine per process."""
from contextlib import closing
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import resource
import sys
from threading import Event
from time import perf_counter, process_time
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[2]
SOURCES={"085":"3d051cf4b910eb3cb27fb3445161b7ac004ebd7a",
         "095":"63d6689026f9d22a801f4577c9eb5434d526970f",
         "096":"91da30d25cb5154ecca812e7076a7873b1e11529"}
# Acoustic references only. Never used to repair or steer the generated response.
CLIPS=[
    ("en-us","Hi, how are you doing?",140),
    ("en-us","Hey, Mia.",150),
    ("en-us","How are you doing today?",175),
    ("en-us","No, that's not what I said.",170),
    ("en-us","Do you remember what we talked about yesterday?",155),
    ("en-us","Please don't move the orange suitcase.",175),
    ("en-us","I'm meeting Rosa at the library on Sunday.",160),
    ("en-us","We only need thirteen boxes, not thirty.",178),
    ("en-us","Switch to English.",148),
    ("en-us","Switch to Spanish.",148),
    ("es-419","Hola, ¿cómo estás?",155),
    ("es-419","¿Te acuerdas de lo que hablamos ayer?",170),
    ("es-419","No voy a comprar esas entradas.",170),
    ("es-419","La biblioteca abre a las nueve de la mañana.",180),
    ("es-419","¿Qué hora es en mi casa?",145),
    ("es-419","Nos quedan tres días para el viaje.",155),
]


def emit(**fields):
    print(json.dumps(fields,ensure_ascii=False,allow_nan=False),flush=True)


def signals(root):
    import numpy as np
    from qa.cognitive.pipeline import synth
    for i,(locale,text,speed) in enumerate(CLIPS):
        a=synth(text,locale,speed)
        if i in (5,13):
            rng=np.random.default_rng(924+i)
            a=a+rng.normal(0,np.sqrt(np.mean(a**2))/10,len(a)).astype('f')
        np.save(root/f"{i}.npy",a,allow_pickle=False)


def recognition(label,home,root,session):
    import numpy as np
    from faster_whisper import WhisperModel
    from asr import words, errors, PIN, SHA
    stream=session.speech
    base=next(root.glob("models*/snapshots/"+PIN))
    assert sha256((base/"model.bin").read_bytes()).hexdigest()==SHA
    start=perf_counter()
    stream.model=WhisperModel(str(base),device="cpu",compute_type="int8",
                              local_files_only=True,cpu_threads=4)
    emit(stage="loaded",seconds=perf_counter()-start,threads=4,asr=SHA)
    for i,(locale,reference,speed) in enumerate(CLIPS):
        language=locale[:2] if label=="explicit" else "auto"
        session.configure(language,False,None)
        pcm=np.load(root/f"{i}.npy",allow_pickle=False)
        stream.record=lambda *a,**kw:pcm
        start,cpu=perf_counter(),process_time()
        try:
            review=session.listen(lambda _:None)
            heard=review["suggestion"]
            failed=None
        except ValueError as e:
            review={}
            failed=str(e)
            heard=""
        elapsed,used=perf_counter()-start,process_time()-cpu
        session.discard()
        emit(stage="asr",id=i+1,language=locale[:2],ref=reference,speed=speed,
             mode=language,noise_db=20 if i in (5,13) else None,
             pcm=sha256(pcm.tobytes()).hexdigest(),failure=failed,review=review,
             words=len(words(reference)),errors=errors(words(reference),words(heard)),
             exact=words(reference)==words(heard),seconds=elapsed,cpu_s=used,
             peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def rendering(home,root,session,voice):
    from qa.rc096.speech_compare import CASES, measure
    assert voice.BASE==home/".mia"/"neural-voice"
    voice.env_python().parent.mkdir(parents=True)
    voice.env_python().symlink_to(sys.executable)
    for name,files in voice.ASSETS.items():
        for f,_ in files:
            assert voice.asset_matches(root/f,f)
            (voice.BASE/f).symlink_to(root/f)
        (voice.BASE/(name+".ready")).touch()
    session.speech_stop=Event()
    if not hasattr(session.voice_renderer,"is_verified_warm"):
        # Only the QA timing label reads this attribute in the older source.
        session.voice_renderer.is_verified_warm=session.voice_renderer.is_warm
    cases=[("Dora","en","It's good to hear from you. How was your afternoon?"),
           ("Dora","es","Nos quedan tres días para el viaje."),
           *CASES[:3],
           ("Dora","en","Try the library next to the station. It has a quiet reading room upstairs and a children's area near the entrance."),
           CASES[-1]]
    for i,case in enumerate(cases):
        emit(stage="tts",id=i+1,**measure(session,*case))


def measure(stage,root,source,label):
    import tempfile
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        home=Path(tmp)
        os.environ["HOME"]=tmp
        sys.path[:0]=[str(source),str(ROOT/"qa/1ef7")]
        import mia_neural_voice as voice
        import mia_voice
        import mia_desktop_session as desktop
        modules=(desktop,voice,mia_voice)
        assert all(Path(p.__file__).resolve().parent==source for p in modules)
        sys.addaudithook(voice.prohibit_network)
        sys.path.append(str(ROOT))
        cfg={} if label=="085" else dict(review_first=True)
        start=perf_counter()
        with closing(desktop.DesktopSession(home/"profile.sqlite3",
                         model=SimpleNamespace(native_rc=label in ("096","threads3")),**cfg)) as session:
            init=perf_counter()-start
            emit(stage="control",revision=SOURCES.get(label,SOURCES["096"]),arm=label,
                 session_s=init,job=os.getenv("GITHUB_RUN_ID"),head=os.getenv("GITHUB_SHA"),
                 source={m.__name__:sha256(Path(m.__file__).read_bytes()).hexdigest() for m in modules},
                 versions={p:version(p) for p in ("kokoro-onnx","piper-tts","onnxruntime","numpy",
                                                 "faster-whisper","ctranslate2","espeakng-loader")},
                 cpu=next(l for l in Path("/proc/cpuinfo").read_text().splitlines() if "model name" in l))
            if stage=="asr":
                recognition(label,home,root,session)
            elif stage=="tts":
                rendering(home,root,session,voice)
            else:
                raise ValueError(stage)


if __name__=="__main__":
    if sys.argv[1]=="signals":
        signals(Path(sys.argv[2]))
    else:
        measure(sys.argv[1],Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve(),sys.argv[4])
