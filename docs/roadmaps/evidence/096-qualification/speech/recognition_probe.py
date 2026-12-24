"""CPU-only recognition on paired, equal PCM. Microphone and LLM disabled."""
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import resource
import sys
import tempfile
from time import perf_counter
from qa.rc096 import recognition as lab
from qa.rc096 import venezuelan_review as ve

EN = (
    "Hi, Mia.", "Hey, Mia.", "How are you?", "How are you doing today?",
    "Do you remember what I told you?", "What did we talk about?",
    "No, that's not what I said.", "Switch to English.", "Switch to Spanish.",
    "Are you using my GPU?", "Hi, how are you doing?",
    "Tell Marisol I left the key with Ben.",
    "I said fourteen, not forty.", "Don't give Maya the blue envelope.",
    "Please meet me at six fifteen, not six fifty.",
)


def bank(audio):
    rng = lab.np.random.default_rng(24122026)
    def noisy(pcm):
        z = rng.normal(size=len(pcm))
        scale = lab.np.sqrt(lab.np.mean(pcm**2)/lab.np.mean(z**2)) * 10**(-10/20)
        return lab.np.clip(pcm+scale*z, -1, 1).astype('f')

    for i, text in enumerate(EN):
        yield "en", "en", text, lab.synth(text, "en-us", 164), None
    for text in (EN[1],EN[12],EN[13]):
        yield "en", "en_noise", text, noisy(lab.synth(text, "en-us", 164)), None
    for a,b in [("Wait for Ben.", "No para Ana."), ("I need twelve.", "No veinte.")]:
        sound = lab.np.concatenate([lab.synth(a, "en-us", 164), lab.np.zeros(9600,"f"),
                                   lab.synth(b, "es-419", 164)])
        yield "en","mixed",a+" "+b,sound,None
    for text in ("¿Qué hora es en mi casa?", "¿Por qué los objetos producen sombra?"):
        yield "es","es_e4",text,lab.synth(text,"es-419",145),None
    refs = json.loads((audio/"texts.json").read_text())
    for idx in (0,1,3,5,8,9):
        source = ve.IDS[idx]
        pcm = ve.asr.read_signal(audio/(source+".wav"))
        yield "es", "ve_noise", refs[source], noisy(pcm),source
    yield "en", "silence", "", lab.np.zeros(32000,"f"), None
    yield "en", "noise_only", "", rng.normal(0,.015,32000).astype("f"), None


def run(base,audio,output):
    sys.addaudithook(ve.offline)
    path = next(base.glob("models*/snapshots/"+lab.PIN))
    assert ve.digest(path/"model.bin")==lab.SHA
    samples=list(bank(audio))
    start=perf_counter()
    model=lab.WhisperModel(str(path),device="cpu",compute_type="int8",cpu_threads=1,local_files_only=True)
    load=perf_counter()-start
    with ExitStack() as stack:
        out=stack.enter_context(output.open("x",encoding="utf8"))
        print(json.dumps(dict(model=lab.SHA,cpu_threads=1,load_s=load,source=ve.SOURCE,
                      changes="Added synthetic Gaussian noise at 10 dB SNR for the six licensed clips.",
                      code={p.name:ve.digest(p) for p in [Path(__file__),Path(lab.__file__),
                            Path("mia_voice.py"),Path("mia_desktop_session.py")]},
                      versions={k:lab.version(k) for k in ("numpy","faster-whisper","ctranslate2",
                          "espeakng-loader","onnxruntime","scipy")})),file=out,flush=True)
        sessions={}
        for mode in ("en","auto","es"):
            temp=stack.enter_context(tempfile.TemporaryDirectory())
            speech=lab.LocalSpeech()
            speech.model=model
            backend=lab.NoInference()
            backend.native_rc=True
            s=lab.DesktopSession(Path(temp)/"qa.sqlite3",model=backend,speech=speech,review_first=True)
            stack.callback(s.close)
            if mode!="en":
                s.configure(mode,False,None)
            assert s.preferences()['language']==mode
            sessions[mode]=s
        for i,(forced,kind,text,pcm,src) in enumerate(samples,1):
            digest=hashlib.sha256(pcm.tobytes()).hexdigest()
            for mode in ((forced,"auto") if i%2 else ("auto",forced)):
                r=lab.review(sessions[mode],text,pcm)
                assert digest==hashlib.sha256(pcm.tobytes()).hexdigest()
                r.update(id=i,mode=mode,group=kind,reference=text,source=src,
                         pcm_sha256=digest,words=len(lab.words(text)),
                         driver_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
                print(json.dumps(r,ensure_ascii=False,allow_nan=False),file=out,flush=True)
                print(i,mode,r["errors"],round(r["seconds"],3),flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
