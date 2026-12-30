"""1E-A synthetic paired diagnostic; no grading replacement or physical claim.

An isolated hosted Ollama is required. Actual production LocalSpeech.transcribe,
DesktopSession.listen/confirm/respond and LocalModel.answer execute. Only the
microphone capture is replaced by independent eSpeak PCM; the operator's
explicit correction is simulated and logged. No playback or real voice model
is asserted. Run the frozen speech graders separately, unchanged.
"""
import argparse
import json
import math
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter
from evaluate_context import restrict_network
from evaluate_model import model_digest
from evaluate_voice import sample
from mia_voice import LocalSpeech, normalize_phrase
from mia_mind import LocalModel, DEFAULT_MODEL
from mia_desktop_session import DesktopSession
from mia_runtime import performance_snapshot

PIN = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
CASES = [
    ("ordinary_en", "Explain why bicycles need brakes.", (("en-us","Explain why bicycles need brakes."),)),
    ("ordinary_es", "Explica por qué flota el hielo.", (("es","Explica por qué flota el hielo."),)),
    ("mixed", "Pana, please explain why rain falls.", (("es","Pana"),("en-us","please explain why rain falls."))),
    ("memory_en", "What is my name?", (("en-us","What is my name?"),)),
    ("memory_es", "¿Cómo me llamo?", (("es","¿Cómo me llamo?"),)),
    ("reasoning", "A box has four packs of six pencils. Three are lost. How many remain?", (("en-us","A box has four packs of six pencils. Three are lost. How many remain?"),)),
]
class SyntheticCapture(LocalSpeech):
    def load(self, download=False):
        # QA preparation downloads an immutable revision, not the mutable
        # alias/main ref that production LocalSpeech normally resolves.
        # Keep cold initialization inside the measured production listen path.
        # Only the diagnostic fixture's model locator is adapted.
        assert not download, "Diagnostic must use the prepared offline snapshot"
        import hashlib
        from huggingface_hub import snapshot_download
        from faster_whisper import WhisperModel
        from evaluate_integrated_speech import PIN as SPEECH_PIN, SHA, MODEL_CACHE
        root = Path(snapshot_download(repo_id="Systran/faster-whisper-base",
                    revision=SPEECH_PIN, cache_dir=str(MODEL_CACHE), local_files_only=True))
        assert root.name == SPEECH_PIN
        assert hashlib.sha256((root / "model.bin").read_bytes()).hexdigest() == SHA
        self.model = WhisperModel(str(root), device="cpu", compute_type="int8",
                                  cpu_threads=4, local_files_only=True)
        return self.model

    def record(self, seconds=20, progress=None, stop=None):
        self.last_record_metrics = {}  # Do not call this microphone timing.
        return self.audio

def stats(values):
    values=sorted(values)
    return None if not values else {"n":len(values),"min":values[0],"median":median(values),
        "p95":values[math.ceil(.95*len(values))-1],"max":values[-1]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    import numpy as np
    sys.addaudithook(restrict_network)
    assert model_digest(DEFAULT_MODEL)==PIN
    rows=[]
    speech=SyntheticCapture()
    model=LocalModel(DEFAULT_MODEL,cpu_threads=4,gpu_layers=0,stream=True)
    def save():
        by_arm={}
        for arm in ("typed","confirmed_voice"):
            subset=[r for r in rows if r["arm"]==arm and "error" not in r]
            by_arm[arm]={k:stats([r[k] for r in subset if isinstance(r.get(k),(int,float))])
                        for k in ("wall_ms","review_ms","reply_ms","asr_ms","repair_ms","answer_calls")}
            for condition in ("not_loaded","cpu","unknown","gpu","hybrid"):
                selected=[r for r in subset if r["before"]["allocation"]["placement"]==condition and r["answer_calls"]]
                by_arm[arm][condition+"_neural_wall_ms"]=stats([r["reply_ms"] for r in selected])
        args.output.write_text(json.dumps({"model_digest":PIN,"runner_options":model.runner_options,
            "scope":"hosted CPU, synthetic capture, explicit simulated confirmation; no playback",
            "rows":rows,"summary":by_arm},ensure_ascii=False,indent=2),encoding="utf-8")
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        signals={}
        for case,_,parts in CASES:
            pieces=[sample(root/"sample.wav",voice,phrase) for voice,phrase in parts]
            signals[case]=np.concatenate([piece for i,p in enumerate(pieces) for piece in ((np.zeros(2400,dtype=np.float32),p) if i else (p,))])
        session=DesktopSession(root/"test.sqlite3",model,speech)
        try:
            session.configure("auto",False,None)
            session.respond("/remember My name is Taylor Reed.",lambda _:None)
            for repeat in range(2):
                for index,(case,reference,_) in enumerate(CASES):
                    order=("typed","confirmed_voice") if (repeat+index)%2==0 else ("confirmed_voice","typed")
                    for arm in order:
                        session.respond("/newchat",lambda _:None)
                        before=performance_snapshot(DEFAULT_MODEL)
                        calls=model.answer_calls
                        row={"case":case,"repeat":repeat,"arm":arm,"reference":reference,"before":before}
                        started=perf_counter()
                        try:
                            if arm=="confirmed_voice":
                                speech.audio=signals[case]
                                review=session.listen(lambda _:None)
                                row["recognition"]=review
                                row["recognition_exact_normalized"]=normalize_phrase(review["original"])==normalize_phrase(reference)
                                row["simulated_explicit_edit"]=review["suggestion"]!=reference
                                # A human would review/edit; no claim that raw ASR
                                # was accepted or accurate. Never replace its log.
                                result=session.confirm(reference,lambda _:None)
                            else:
                                result=session.respond(reference,lambda _:None)
                            elapsed=(perf_counter()-started)*1000
                            trace=dict(session.pipeline_timings)
                            answer_calls=model.answer_calls-calls
                            row.update(answer=result["text"],wall_ms=round(elapsed,3),
                                reply_ms=trace["routing_context_and_reply_ms"],answer_calls=answer_calls,
                                review_ms=trace.get("backend_review_to_confirmation_submit_ms"),
                                asr_ms=trace.get("asr_total_ms"),repair_ms=trace.get("transcript_repair_ms"),
                                trace=trace,context=dict(session.mind.context_stats),
                                model_metrics=dict(model.last_metrics) if answer_calls else {},
                                confirmed_text=reference,
                                expected_answer_value="Taylor Reed" if case.startswith("memory") else "21" if case=="reasoning" else None,
                                manual_review_required=True)
                        except Exception as exc:
                            row.update(error=type(exc).__name__,wall_ms=round((perf_counter()-started)*1000,3),
                                       answer_calls=model.answer_calls-calls,trace=dict(session.pipeline_timings))
                        row["after"]=performance_snapshot(DEFAULT_MODEL)
                        rows.append(row)
                        print(json.dumps(row,ensure_ascii=False),flush=True)
                        save()
        finally:
            session.close()
    print(json.dumps({"diagnostic_rows":len(rows),"errors":sum("error" in r for r in rows)}),flush=True)
    # A rejected speech sample is evidence, not a fabricated confirmed result.
    # This workflow checks collection, not final speech/cognitive acceptance.
    return int(len(rows)!=24 or any("error" in r for r in rows))
if __name__=="__main__":
    raise SystemExit(main())
