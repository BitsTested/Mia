"""Paired Auto-mode test of short bilingual phrases and same-language controls."""
from contextlib import closing
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from types import SimpleNamespace, MethodType
from unittest.mock import patch


# Each sentence occurs as both a continuation in the original language and a
# deliberate language change. Use the same PCM for both scheduling arms.
PHRASES = (
    ("Good morning.", "How are you?", "Buenos días.", "¿Cómo estás?"),
    ("I have a ticket.", "I need two.", "Tengo una entrada.", "Necesito dos."),
    ("Keep the book.", "Return the pen.", "Guarda el libro.", "Devuelve el lápiz."),
    ("I can't come.", "I have to work.", "No puedo ir.", "Tengo trabajo."),
    ("Call my mom.", "Don't call Sam.", "Llama a mamá.", "No llames a Juan."),
    ("Where is my phone?", "I can't find it.", "¿Dónde está mi móvil?", "No lo encuentro."),
    ("This is mine.", "That's yours.", "Esto es mío.", "Eso es tuyo."),
    ("The train is late.", "Wait for me.", "El tren va tarde.", "Espérame."),
)


def clips(root):

    import numpy as np
    from qa.cognitive.pipeline import synth
    for i, case in enumerate(PHRASES):
        wav = [synth(text, "en-us" if n<2 else "es-419", 156+(i%3)*8) for n,text in enumerate(case)]
        for first, second in ((0,1), (0,3), (2,3), (2,1)):
            pcm = np.concatenate((wav[first], np.zeros(9600,'f'), wav[second]))
            yield i, ("en" if first==0 else "es")+("-en" if second==1 else "-es"), case[first]+" "+case[second], pcm


def read_clips(root):
    from qa.rc096.venezuelan_review import IDS
    from scipy.io.wavfile import read
    from scipy.signal import resample_poly
    from math import gcd
    import numpy as np
    # Read speech is a monolingual control. Exclude no clips if an archive
    # was obtained. Keep derived excerpts under the cited source licence.
    folder = root/"slr75"
    if (folder/"texts.json").is_file():
        refs = json.loads((folder/"texts.json").read_bytes())
        assert set(refs) == set(IDS)
        for name in IDS:
            rate,pcm = read(folder/(name+".wav"))
            assert pcm.dtype == np.int16 and pcm.ndim in (1,2)
            pcm = pcm.astype("f")/32768.0
            if pcm.ndim == 2:
                pcm = pcm.mean(axis=1)
            factor = gcd(rate,16000)
            yield name, "es-VE", refs[name], resample_poly(pcm,16000//factor,rate//factor).astype("f")


def run(root, read_only):
    from qa.rc096.venezuelan_review import SOURCE, asr, digest, offline, review
    from qa.experience.speech import emit
    import mia_voice as voice
    from mia_desktop_session import DesktopSession
    sys.addaudithook(offline)
    # Use only the transcribe method of a private, one-line source variant.
    # Same session, type checks, detection scores, thresholds for each clause,
    # waveform, model and transcription options. No alteration of score values.
    control = Path(voice.__file__)
    assert control.parent == root/"control" and digest(control) == "c22d38d6233600710d4b30bb86a19269e6229429b39652f51cab6cc861830a66"
    source = control.read_text()
    gate = "(info is None or info.language_probability < .5)"
    assert source.count(gate)==1
    variant = Path.home()/"auto_pause.py"
    variant.write_text(source.replace(gate,"True"))
    spec = spec_from_file_location("auto_pause",variant)
    changed = module_from_spec(spec)
    sys.modules[spec.name] = changed
    spec.loader.exec_module(changed)
    base = next(root.glob("models*/snapshots/"+asr.PIN))
    assert digest(base/"model.bin")==asr.SHA
    speech = voice.LocalSpeech()
    speech.model_name = str(base)
    speech.load(download=False)
    emit(kind="setup", source=os.environ["CONTROL"], voice=digest(control), variant=digest(variant),
         model=asr.SHA, head=os.getenv("GITHUB_SHA"), job=os.getenv("GITHUB_RUN_ID"),
         cpu=next(l.strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if "model name" in l),
         threads=voice.recognition_cpu_threads(),
         slr75=SOURCE if read_only else None)
    decode = speech._segments
    def instrument(model,audio,language,**kw):
        parts, meta = decode(model,audio,language,**kw)
        detector.append([language,meta.language,round(float(meta.language_probability),5)])
        return parts,meta
    with closing(DesktopSession(Path.home()/"review.db",model=SimpleNamespace(native_rc=True,answer_calls=0),
                                speech=speech,review_first=True)) as session:
        if read_only:
            assert (root/"slr75/texts.json").is_file()
        stream = read_clips(root) if read_only else clips(root)
        for index,(case,languages,ref,pcm) in enumerate(stream):
            split = voice._clause_break(pcm)
            arms = [("original",speech.transcribe),("all_pauses",MethodType(changed.LocalSpeech.transcribe,speech))]
            if not split:
                arms.pop()  # Identical path without a qualifying pause.
            if read_only:
                arms.append(("explicit_es",speech.transcribe))
            if (index + index//4)%2:
                arms.reverse()
            for arm,method in arms:
                detector = []
                with patch.object(speech,"_segments",instrument),patch.object(speech,"transcribe",method):
                    wall,cpu = perf_counter(), process_time()
                    try:
                        result = review(session,pcm,ref,"es" if arm=="explicit_es" else "auto")
                    except ValueError as exc:
                        if not str(exc).startswith("Speech was too uncertain.") or session.pending is not None:
                            raise
                        result=dict(listen_ms=1000*(perf_counter()-wall),errors=len(asr.words(ref)),draft="",
                                    recognition_failed=True,pending_review=False,failure=str(exc))
                        session.discard()
                    cpu_s = process_time()-cpu
                emit(kind="review", id=case, arm=arm, reference=ref, languages=languages, words=len(asr.words(ref)),
                     pcm_sha256=sha256(pcm.tobytes()).hexdigest(), split=split, frames=len(pcm), detector=detector,
                     cpu_s=cpu_s, peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, **result)


if __name__=="__main__":
    root = Path(sys.argv[1]).resolve()
    with TemporaryDirectory(dir=root) as tmp:
        os.environ["HOME"]=tmp
        os.chdir(root/"control")
        sys.path.insert(0,str(root/"control"))
        run(root, "--read" in sys.argv[2:])
