"""Phase II matched speech pipeline and held-back questions, synthetic human approval."""
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter
import resource
import sys

from qa.cognitive.pipeline import (synth, local, Session, WhisperModel, PIN, SHA, voice, desktop,
                                   v, cpu, NATIVE, MODEL, np, group_rss_kib)
from asr import words, errors


def cases(corpus):
    # Preserve call order and WPM of the preceding integrated experiment.
    for name, language, text in (
        ("matched","en-us","Hello, how are you doing?"),
        ("matched","en-us","How can I keep a book dry in my bag?"),
        ("matched","es-419","¿Qué hora es en mi casa?"),
        ("matched","en-us","Do you know where I live?"),
        ("fresh","en-us","Why does a straw look bent in a glass of water?"),
        ("fresh","es-419","¿Por qué los objetos producen sombra?"),
    ):
        yield name,text,synth(text,language,145)
    root = Path("docs/roadmaps/evidence/096-architecture/speech")
    for file, ident in (("base",22),("base",20),("male-base",108)):
        rows = map(json.loads,(root/(file+".jsonl")).read_text().splitlines())
        row = next(r for r in rows if r["id"]==ident)
        pcm = np.load(corpus/f"{ident}.npy",allow_pickle=False)
        assert hashlib.sha256(pcm.tobytes()).hexdigest()==row["pcm_sha256"]
        yield row["source"],row["reference"],pcm


def run(binary,store,corpus):
    sys.addaudithook(local)
    base = next(Path(os.environ["WHISPER_CACHE"]).glob("models*/snapshots/"+PIN))
    with open(base/"model.bin","rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest()!=SHA:
            raise ValueError("Missing verified ASR assets")
    t = perf_counter()
    speech = v.LocalSpeech()
    speech.model = WhisperModel(str(base), device="cpu",compute_type="int8",
                                cpu_threads=1,local_files_only=True)
    startup = {"asr_s":perf_counter()-t}
    source = desktop.DesktopSession(Path(os.environ["TMPDIR"])/"phase2-spoken.db",
                                    object(),speech,selective_repair=True)
    source.configure("auto",False,None)
    t = perf_counter()
    if not voice.ready("Dora"):
        raise ValueError("Missing verified voice")
    voices = {"Dora":voice.load_engine("Dora",threads=1)}
    startup["voice_s"] = perf_counter()-t
    with cpu(NATIVE,binary,store,threads=2) as (engine,log):
        startup["server_s"] = engine.startup
        lab = Session(engine)
        lab.grant("microphone",authorized=True)
        lab.monitor.observe(engine=NATIVE,model=MODEL,gpu_active=False,recognition=True)
        try:
            for i,(name,text,audio) in enumerate(cases(corpus),1):
                row = dict(id=i,reference=text,source=name,sha256=hashlib.sha256(audio.tobytes()).hexdigest(),
                           startup=startup,capture_end_s=0,first_visible_s=None,first_audible_s=None,
                           playback_complete_s=None,sample_seconds=len(audio)/16000)
                speech.record = lambda *args,**kwargs: audio
                ticket = lab.begin_audio()
                t = perf_counter()
                try:
                    review = source.listen(lambda _:None)
                except ValueError as err:
                    row.update(failure="asr",error=str(err),asr_s=perf_counter()-t)
                    lab.interrupt()
                    print(json.dumps(row,ensure_ascii=False),flush=True)
                    continue
                heard = review["original"]
                source.discard()
                lab.review(ticket,heard,detected=review["language"],uncertain=True)
                draft = perf_counter()
                job = lab.confirm(ticket,text,approved=True)
                confirmed = perf_counter()
                result = job.result()
                finished = perf_counter()
                m = result.metrics
                row.update(heard=heard,edited=text!=heard,errors=errors(words(text),words(heard)),
                           words=len(words(text)),recognition=review["language"],retry=review["recognition_retry"],
                           asr_s=draft-t,simulated_confirmed_s=confirmed-t,
                           first_text_estimate_s=draft-t+m["preparation_s"]+m["first_s"] if m.get("first_s") else None,
                           complete_text_s=finished-t,answer=result.answer,failure=result.failure,metrics=m)
                if result.answer:
                    data = voice.synthesize(result.answer,"Dora",m["audit"]["language"],engines=voices)
                    generated = perf_counter()
                    cues = voice.wave_visemes(data)
                    ready = perf_counter()
                    row.update(synthesis_s=generated-finished,cues_s=ready-generated,mouth_cues=len(cues),
                               waveform_ready_s=ready-t,audio_sha256=hashlib.sha256(data).hexdigest())
                row.update(driver_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                           inference_rss_kib=group_rss_kib(engine.adapter.proc.pid))
                print(json.dumps(row,ensure_ascii=False),flush=True)
        finally:
            lab.shutdown(wait=True)
            source.close()


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
