"""Actual offline ASR -> CLI confirmation -> existing local LLM.
Synthetic audio source, no microphone or playback certification.
"""
import json,sys,tempfile,re,hashlib
from pathlib import Path
from time import perf_counter
from huggingface_hub import snapshot_download
from faster_whisper import WhisperModel
from evaluate_voice import sample
from evaluate_context import restrict_network
from evaluate_model import BenchmarkModel,model_digest
from mia_mind import DEFAULT_MODEL
from mia_voice import LocalSpeech,MODEL_NAME,MODEL_CACHE,VoiceSession
from mia_cognition import CognitiveMind
from evaluate_integrated_speech import PIN,SHA
from mia_runtime import performance_snapshot

def emit(k,v):print(json.dumps({k:v},ensure_ascii=False),flush=True)
def main():
    assert MODEL_NAME=="base"
    sys.addaudithook(restrict_network)
    digest=model_digest(DEFAULT_MODEL)
    assert digest=="0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
    start=perf_counter()
    p=Path(snapshot_download(repo_id="Systran/faster-whisper-base",revision=PIN,cache_dir=str(MODEL_CACHE),local_files_only=True))
    assert hashlib.sha256((p/"model.bin").read_bytes()).hexdigest()==SHA
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        class Speech(LocalSpeech):
            def record(self,seconds):return self.audio
        speech=Speech()
        speech.model=WhisperModel(str(p),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
        emit("load",{"model":MODEL_NAME,"revision":PIN,"ms":(perf_counter()-start)*1000})
        adapter=BenchmarkModel(DEFAULT_MODEL,cpu_threads=4,gpu_layers=0,stream_timings=True)
        mind=CognitiveMind(root/"synthetic.sqlite3",adapter)
        try:
            voice=VoiceSession(mind,speech)
            results=[]
            for lang,reference,words,expected in [
                ("en-us","Translate the word hello into Spanish.",("translate","hello","spanish"),"hola"),
                ("es","Traduce al inglés las palabras buenos días.",("traduce","inglés","buenos","días"),"good morning")]:
                speech.audio=sample(root/"fixture.wav",lang,reference)
                for cancel in (True,False):
                    shown=[];before=adapter.answer_calls;memories=mind.state()["memory_count"]
                    t=perf_counter()
                    handled,accepted=voice.handle("/listen 2",ask=lambda _: "/cancel" if cancel else "",show=shown.append)
                    asr_ms=(perf_counter()-t)*1000
                    assert handled and adapter.answer_calls==before and mind.state()["memory_count"]==memories
                    row={"reference":reference,"cancel":cancel,"accepted":accepted,"asr_and_review_ms":asr_ms,"messages":shown}
                    if cancel:
                        assert accepted is None
                        row["pass"]=True
                    else:
                        # Never inject a corrected or expected command. If the
                        # accepted text is wrong, preserve that failure and
                        # still evaluate actual resulting response where safe.
                        if accepted is not None:
                            mind.awareness.observe_input("confirmed_voice")
                            if voice.reply_language:mind._language(voice.reply_language)
                            t=perf_counter();answer=mind.respond(accepted)
                            row.update(answer=answer,llm_ms=(perf_counter()-t)*1000,
                                route=mind.state()["last_decision"]["outcome"],metrics=dict(adapter.last_metrics),
                                neural_calls=adapter.answer_calls-before)
                            row["pass"]=(all(w in accepted.casefold() for w in words) and
                                row["route"]=="generated_unverified" and row["neural_calls"]==1 and
                                expected in answer.casefold())
                        else:row["pass"]=False
                        assert mind.state()["memory_count"]==memories
                    results.append(row);emit("sequential_trial",row)
                    emit("resources",performance_snapshot(DEFAULT_MODEL))
                mind.respond("/newchat")
            assert mind.db.execute("SELECT count(*) FROM speech_corrections").fetchone()[0]==0
            emit("sequential_summary",{"passes":sum(r["pass"] for r in results),"total":len(results),
                 "actual_confirmed_passes":sum(r["pass"] and not r["cancel"] for r in results),
                 "actual_confirmed_total":2,"no_unconfirmed_persistence":True,
                 "limitations":"Synthetic audio; no microphone, actual TTS/speaker or physical target."})
            return int(not all(r["pass"] for r in results))
        finally:mind.close()
if __name__=="__main__":raise SystemExit(main())
