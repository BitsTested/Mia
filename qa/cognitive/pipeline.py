import ctypes as c, espeakng_loader as el
import json,numpy as np
from pathlib import Path
import subprocess,os,wave
from scipy.signal import resample_poly
D=Path(os.environ['TMPDIR'])
lib=el.load_library()
rate=lib.espeak_Initialize(2,0,str(Path(el.get_data_path()).parent).encode(),0)
assert rate>=16000, rate
chunks=[]
@c.CFUNCTYPE(c.c_int,c.c_void_p,c.c_int,c.c_void_p)
def cb(ptr,n,events):
 if ptr and n: chunks.append(c.string_at(ptr,n*2))
 return 0
lib.espeak_SetSynthCallback(cb)
def synth(text,voice,speed):
 assert lib.espeak_SetVoiceByName(voice.replace("en-gb","en").encode())==0,voice
 assert lib.espeak_SetParameter(1,speed,0)==0
 chunks.clear()
 b=text.encode('utf8')
 assert lib.espeak_Synth(b,len(b)+1,0,1,0,1|4096,None,None)==0
 data=np.frombuffer(b''.join(chunks),dtype='<i2').astype('f')/32768
 return resample_poly(data,16000,rate).astype('f')
import time,resource,hashlib,sys
from faster_whisper import WhisperModel
import mia_voice as v, mia_desktop_session as desktop, mia_neural_voice as voice
from cognitive_lab.session import Session
from qa.cognitive.owned import cpu, NATIVE
from qa.architecture.backend_pair import group_rss_kib, MODEL
from qa.cognitive.run import ticks
sys.path.insert(0,'qa/1ef7')
from asr import PIN,SHA


def local(event,args):
    if event=="socket.connect" and args[1][0]!="127.0.0.1":
        raise RuntimeError("Offline sockets only")


def run(binary,store):
    sys.addaudithook(local)
    base=next(Path(os.environ['WHISPER_CACHE']).glob('models*/snapshots/'+PIN))
    with open(base/'model.bin','rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=SHA:
            raise ValueError("ASR model not verified")
    start=time.perf_counter()
    speech=v.LocalSpeech()
    speech.model=WhisperModel(str(base),device='cpu',compute_type='int8',cpu_threads=1,local_files_only=True)
    init=time.perf_counter()-start
    source=desktop.DesktopSession(D/'qa-spoken.db',object(),speech,selective_repair=True)
    source.configure("auto",False,None)
    start=time.perf_counter()
    if not voice.ready("Dora"):
        raise ValueError("Missing verified voice")
    voices={"Dora":voice.load_engine("Dora",threads=1)}
    voice_init=time.perf_counter()-start
    with cpu(NATIVE,binary,store,threads=2) as (engine,log):
        lab=Session(engine)
        lab.grant("microphone",authorized=True)
        lab.monitor.observe(engine=NATIVE,model=MODEL,gpu_active=False,recognition=True)
        try:
            for reference,lang in (("Hello, how are you doing?","en-us"),
                    ("How can I keep a book dry in my bag?","en-us"),("¿Qué hora es en mi casa?","es-419"),
                    ("Do you know where I live?","en-us")):
                audio=synth(reference,lang,145)
                speech.record=lambda *a,**kw:audio
                t=lab.begin_audio()
                end=time.perf_counter()
                try:
                    review=source.listen(lambda _:None)
                except ValueError:
                    lab.interrupt()
                    print(json.dumps(dict(reference=reference,failure="asr",asr_s=time.perf_counter()-end)),flush=True)
                    continue
                heard=review["original"]
                source.discard()
                draft=lab.review(t,heard,detected=review["language"],uncertain=True)
                available=time.perf_counter()
                # Known synthetic reference is the simulated operator. Count every edit.
                result=lab.confirm(t,reference,approved=True).result()
                finished=time.perf_counter()
                cues=[]
                ready=None
                if result.answer:
                    data=voice.synthesize(result.answer,"Dora",result.metrics["audit"]["language"],engines=voices)
                    cues=voice.wave_visemes(data)
                    ready=time.perf_counter()
                print(json.dumps(dict(reference=reference,heard=heard,edited=heard!=reference,
                    recognition=review["language"],init_asr_s=init,init_voice_s=voice_init,
                    init_llm_s=engine.startup,asr_s=available-end,confirmation="simulated",first_audible_s=None,
                    first_text_from_capture_s=(available-end+result.metrics["preparation_s"]+result.metrics["first_s"]
                                               if result.metrics.get("first_s") else None),
                    complete_text_from_capture_s=finished-end,voice_ready_s=ready-finished if ready else None,
                    pipeline_s=ready-end if ready else None,mouth_cues=len(cues),
                    answer=result.answer,failure=result.failure,metrics=result.metrics,
                    driver_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    inference_rss_kib=group_rss_kib(engine.adapter.proc.pid)),ensure_ascii=False),flush=True)
        finally:
            lab.shutdown(wait=True)
            source.close()


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
