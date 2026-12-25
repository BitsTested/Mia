"""One-factor experiments on a pristine 4d8aaa9 worktree. Synthetic inputs or optional public read recordings.

No microphone, training, transcript repair or actual speaker playback.
Each timing arm gets its own temporary home. Real inference only in pipeline().
"""
from contextlib import closing, nullcontext
from hashlib import sha256
from pathlib import Path
import os
import resource
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from types import SimpleNamespace
from unittest.mock import patch

FROZEN = "4d8aaa94226628d249ae29a1da7a623b6a5fb76d"
SESSIONS = (
    (
        ("en-us", "Hi, how are you doing?", 153),
        ("en-us", "Why does bread turn brown in the toaster?", 147),
        ("en-us", "Can you explain that to a seven year old?", 168),
        ("en-us", "We might meet at the library but nobody has confirmed the date. Can you write a short note for Ben?", 158),
        ("en-us", "Change the place to the museum and leave the date open.", 165),
        ("en-us", "How could I get better at drawing faces?", 158),
    ),
    (
        ("es-419", "Hola, ¿cómo va tu día?", 140),
        ("es-419", "Tengo dos plantas en la ventana. ¿Por qué crecen hacia la luz?", 143),
        ("es-419", "¿Me explicas eso en dos frases cortas?", 168),
        ("en-us", "Can you tell me the same thing in English?", 165),
        ("en-us", "A different question. My sister lent me her flute. I lent her a violin. What do I owe her?", 164),
        ("en-us", "She's given the violin back. Now who owes what?", 162),
    )
)

# "Hi" and "Switch" are exposed controls. The remaining tests use new wordings.
ACOUSTICS = [
    ("en-us","Hi, how are you doing?",145,None),
    ("en-us","Switch to English.",148,None),
    ("en-us","Hello, Mia. How's your day been?",164,None),
    ("en-us","I, how are you doing?",154,None),
    ("en-us","Oh, hey there. What were we saying?",176,16),
    ("en-us","Could you go back to Spanish now?",170,None),
    ("en-us","Um, what did I tell you earlier?",162,None),
    ("en-us","I meant fifteen bottles, not fifty.",158,None),
    ("en-us","Don't give Liz the red folder.",162,None),
    ("en-us","Nora never asked Sam to stay.",148,12),
    ("en-us","We need thirty chairs and thirteen tables.",161,None),
    ("en-us","Please set three aside for me.",175,None),
    ("en-us","I'm not leaving until eight fifteen.",181,None),
    ("en-us","Send that to Paula, not to Pablo.",154,10),
    ("es-419","Hola, Mía, ¿cómo has estado?",140,None),
    ("es-419","¿Qué tal te fue esta mañana?",157,None),
    ("es-419","Quiero seguir en español, por favor.",148,None),
    ("es-419","¿De qué estábamos hablando?",173,None),
    ("es-419","Eh, bueno, yo no dije eso.",169,15),
    ("es-419","Necesito doce sobres y dos cajas.",154,None),
    ("es-419","A Marta le presté la cámara.",143,None),
    ("es-419","No puedo ir a las nueve.",156,None),
    ("es-419","No son sesenta, son dieciséis.",171,None),
    ("es-419","El ensayo empieza a las cinco y cuarto.",160,None),
    ("es-419","La llave es de Raúl, no es mía.",164,12),
    ("es-419","Alicia nunca habló con Diana.",151,10),
]


def acoustic_cases(root):
    import numpy as np
    from qa.cognitive.pipeline import synth
    from qa.rc096.venezuelan_review import IDS, asr
    import json
    for i, (locale, text, speed, noise) in enumerate(ACOUSTICS, 1):
        pcm = synth(text,locale,speed)
        if noise:
            sigma = np.sqrt(np.mean(pcm**2)) / 10**(noise / 20)
            pcm = np.clip(pcm + np.random.default_rng(1530+i).normal(0,sigma,len(pcm)), -1, 1).astype('f')
        yield str(i), locale[:2], text, noise, pcm
    for n, (a, b, lang) in enumerate((
            ("Leave my keys here.", "No las muevas.", "en-us"),
            ("No son cinco.", "I need six.", "es-419"),
            ("Please call my sister.", "Se llama Inés.", "en-us"),
            ("Te devuelvo el libro.", "Not the map.", "es-419")), 1):
        other = "en-us" if lang == "es-419" else "es-419"
        pcm = np.concatenate((synth(a,lang,155), np.zeros(9600,'f'), synth(b,other,154)))
        yield 'mixed-'+str(n), "mixed", a+' '+b, None, pcm
    yield 'silence', 'none', '', None, np.zeros(32000,'f')
    yield 'noise', 'none', '', None, np.random.default_rng(8761).normal(0,.01,32000).astype('f')
    source = root / 'slr75'
    if (source/'texts.json').is_file():
        refs = json.loads((source/'texts.json').read_bytes())
        for clip in IDS:
            yield clip, "es-VE", refs[clip], None, asr.read_signal(source/(clip+'.wav'))


def acoustic(root, source):
    """Change Whisper's segment boundary tokens only, retain word timing and review."""
    from qa.rc096.venezuelan_review import asr, digest, offline, review, SOURCE
    from qa.experience.speech import emit
    import mia_voice as voice
    from mia_desktop_session import DesktopSession
    from importlib.metadata import version
    sys.addaudithook(offline)
    base = next(root.glob('models*/snapshots/'+asr.PIN))
    assert digest(base/'model.bin') == asr.SHA and Path(voice.__file__).parent == source
    speech = voice.LocalSpeech()
    speech.model_name = str(base)
    speech.load(download=False)
    original = speech._segments

    def variant(model, audio, language, *, deterministic):
        def transcribe(pcm, **options):
            assert 'without_timestamps' not in options and options["word_timestamps"] is True
            assert options["beam_size"] == 5 and options["vad_filter"]
            return model.transcribe(pcm, **options, without_timestamps=True)
        return original(SimpleNamespace(transcribe=transcribe), audio, language, deterministic=deterministic)

    emit(kind="setup", source=FROZEN, model=asr.SHA, voice=digest(Path(voice.__file__)),
         job=os.environ["GITHUB_RUN_ID"], head=os.environ["GITHUB_SHA"],
         cpu=next(l.strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if 'model name' in l),
         threads=voice.recognition_cpu_threads(), slr75=SOURCE if (root/'slr75/texts.json').exists() else None,
         versions={pkg:version(pkg) for pkg in ("faster-whisper","numpy","ctranslate2","espeakng-loader")})
    with closing(DesktopSession(Path.home()/"test.sqlite3", model=SimpleNamespace(native_rc=True,answer_calls=0),
                                speech=speech, review_first=True)) as session:
        for i,(ident, lang, text, noise, pcm) in enumerate(acoustic_cases(root)):
            modes = ["auto"] if lang == "mixed" else ["en","es","auto"] if not text else [lang[:2],"auto"]
            for index,mode in enumerate(modes):
                arms = ["original","no_segment_tokens"]
                if (i+index)%2: arms.reverse()
                for arm in arms:
                    change = nullcontext() if arm == "original" else patch.object(speech, "_segments", variant)
                    with change:
                        start, cpu = perf_counter(), process_time()
                        try:
                            row = review(session, pcm, text, mode)
                        except ValueError as exc:
                            if (not str(exc).startswith("Speech was too uncertain.") or session.pending is not None
                                    or session.model.answer_calls or session.pipeline_timings["repair_attempts"]):
                                raise
                            row = dict(mode=mode, listen_ms=1000*(perf_counter()-start),
                                       recognition_failed=True, pending_review=False, draft="", original="",
                                       language=None, retry=True, errors=len(asr.words(text)), failure=str(exc))
                            session.discard()
                        row["cpu_s"] = process_time()-cpu
                    emit(kind="review", id=ident, arm=arm, order=arms, reference=text,
                         words=len(asr.words(text)), locale=lang, noise_db=noise,
                         pcm_sha256=sha256(pcm.tobytes()).hexdigest(),
                         peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, **row)


def schedule(text, *, verified=False):
    """Schedule two sequential renders only after verification. Keep all exclusions."""
    import mia_stream_speech as stream
    first = stream.early_group(text, verified=verified)
    if not verified or len(text)<84 or stream._STRUCTURED.search(text):
        return first
    # Permit at most a 50% longer suffix after a complete first sentence.
    # Use the original grammar and abbreviation checks by testing a bounded
    # prefix for eligibility, without changing any text given to synthesis.
    for stop in stream._BOUNDARY.finditer(text,0,340):
        end = stop.start()+len(stop.group().rstrip())
        if 42 <= end < len(text)-end <= 1.5*end:
            prefix = stream.early_group(text[:2*end],verified=True)
            if prefix == text[:end]:
                return prefix
    return first


def pipeline(root,source,block,arm):
    from qa.experience import speech_pipeline as old
    from qa.rc096 import spoken_groups as lab
    import mia_desktop_session as desktop
    import mia_neural_voice
    # Simulate a user's confirmation of an imperfect greeting. The PCM,
    # reference, original review suggestion and ASR grade still stay intact.
    assert Path(desktop.__file__).parent == source and mia_neural_voice.BASE.parent.parent == Path.home()
    old.SESSIONS = SESSIONS
    original = lab.turn

    def observe(session, reference, pcm, engine, row):
        row["submitted"] = "I, how are you doing?" if block == 0 and row["id"] == 1 else reference
        confirm = session.confirm
        def commit(value, *a, **kw):
            assert value == reference and session.pending is not None
            return confirm(row["submitted"], *a, **kw)
        with patch.object(session, "confirm", commit):
            original(session,reference,pcm,engine,row)
        if row["submitted"] != reference:
            row["confirmation"] = "simulated, deliberate imperfect greeting"
        if row.get('delivered') and len(row['delivered'])==2:
            head, tail = row['delivered']
            row["estimated_margin_s"] = head["ready_s"]+head["duration_s"]-tail["ready_s"]

    active = patch.object(desktop,"early_group",schedule) if arm == "earlier" else nullcontext()
    with active,patch.object(lab,"turn",observe):
        old.run(root,source,block,arm,Path.home())


def render(root,source):
    """Isolate the effect of sentence balance from changes in generated text."""
    from qa.rc096 import speech_compare as lab
    import mia_desktop_session as desktop
    assert Path(desktop.__file__).parent == source
    cases = [
        ("en", "The green marker is still inside the drawer. You can find the red pencil on the desk near the window."),
        ("es", "La reunión tiene lugar en el salón del colegio. El grupo va a llevar sus cuadernos a la clase de dibujo."),
        ("en", "The stars seem to move as the earth rotates. The moon will also change its position across the evening sky."),
        ("es", "Tengo tres cuadernos y cinco lápices de colores. Si me prestas otra libreta, la puedo usar para mis dibujos."),
        ("en", "My friend says the library might close today. We still need to confirm the actual opening hours before we go."),
        ("es", "La excursión será el martes de la semana que viene. Podemos llamar a los demás para recordarles que deben traer sus botas."),
    ]
    # One cold start, then reverse the order of the
    # repeated texts every other pair. Measure() clears replay between turns.
    first = lab.CASES[0]
    lab.CASES = (first, *(("Dora",lang,text) for lang,text in cases for _ in range(2)),lab.CASES[-1])
    orig = lab.measure
    n = 0
    def trial(session,name,lang,text):
        nonlocal n
        i = n
        n += 1
        if i in (0,len(lab.CASES)-1):
            return dict(arm="control_voice", **orig(session,name,lang,text))
        assert schedule(text,verified=True) and not desktop.early_group(text,verified=True)
        treatment = ((i-1)%2 == (1-(i-1)//2%2))
        arm = "earlier" if treatment else "original"
        with patch.object(desktop,"early_group",schedule) if treatment else nullcontext():
            row = orig(session,name,lang,text)
            assert len(row["clips"]) == (2 if treatment else 1)
        return dict(arm=arm,id=1+(i-1)//2,**row)
    # Some CI hosts expose no cgroup limit files. Record that absence while
    # retaining the original measurement and all voice-integrity checks.
    read = Path.read_text
    def metric(path, *args, **kwargs):
        if path in (Path("/sys/fs/cgroup/cpu.max"), Path("/sys/fs/cgroup/memory.max")) and not path.exists():
            return "unavailable"
        return read(path, *args, **kwargs)
    with patch.object(Path, "read_text", metric), patch.object(lab, "measure", trial):
        lab.run(root)


if __name__ == "__main__":
    mode, path, *args = sys.argv[1:]
    root = Path(path).resolve()
    source = root/'control'
    with TemporaryDirectory(dir=root) as tmp:
        os.environ.update(HOME=tmp, APP_CHECKPOINT=FROZEN)
        os.chdir(source)
        sys.path[:0] = [str(source),str(source/'qa/1ef7')]
        if mode == 'acoustic':
            acoustic(root,source)
        elif mode == 'render':
            render(root,source)
        elif mode == 'pipeline':
            pipeline(root,source,int(args[0]),args[1])
        else:
            raise ValueError(mode)
