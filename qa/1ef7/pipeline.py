"""Single isolated full recognition–confirmation–generation–preparation fixture."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from faster_whisper import WhisperModel
from huggingface_hub import snapshot_download
from asr import PIN, SHA, read_signal
from mia_acceleration import installed_digest
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel
from mia_runtime import _local_json
from mia_runtime_probe import PINNED_TAG,PINNED_DIGEST
from mia_voice import LocalSpeech
import mia_neural_voice as voice


def run(args):
    if installed_digest(_local_json("tags",args.port))!=PINNED_DIGEST:
        raise ValueError("Conversation model digest mismatch.")
    voice.BASE=args.voice_assets
    if not all(voice.asset_matches(args.voice_assets/name,name) for name,_ in voice.ASSETS["Claude"]):
        raise ValueError("Pinned Claude audio asset missing.")
    start=perf_counter()
    path=Path(snapshot_download("Systran/faster-whisper-base",revision=PIN,cache_dir=args.whisper,
                                local_files_only=True,allow_patterns=["*.json","*.bin","*.txt"]))
    with (path/"model.bin").open("rb") as file:
        if hashlib.file_digest(file,"sha256").hexdigest()!=SHA:
            raise ValueError("Recognition model digest mismatch.")
    validated=perf_counter()
    speech=LocalSpeech()
    speech.model=WhisperModel(str(path),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
    asr_ready=perf_counter()
    audio=read_signal(args.input)
    voice_engines={"Claude":voice.load_engine("Claude")}
    voice_ready=perf_counter()
    speech.record=lambda *_args,**_kwargs:audio
    options=dict(cpu_threads=2,gpu_layers=0,api_port=args.port,stream=True,standalone_prompt=True)
    with TemporaryDirectory() as folder:
        model=LocalModel(PINNED_TAG,**options)
        session=DesktopSession(Path(folder)/"synthetic-pipeline.sqlite3",model=model,speech=speech,selective_repair=True)
        try:
            session.configure("es",True,None)
            spoken_complete=perf_counter()
            review=session.listen(lambda _status:None)
            first_review=perf_counter()
            confirmed=review.get("question_option") if args.question_form else review["original"]
            if confirmed is None:
                raise RuntimeError("This fixture did not offer an alternative question form.")
            result=session.confirm(confirmed,lambda _status:None)
            text_ready=perf_counter()
            if session.mind.turn_outcome!="generated_unverified":
                raise RuntimeError(result["text"])
            rendered=voice.synthesize(result["text"],"Claude","es",voice_engines,regional=True)
            lip=voice.wave_visemes(rendered)
            audio_ready=perf_counter()
            assert lip and rendered
            data={"recognition":"pinned Base CPU int8; WAV injected at capture boundary",
                  "runtime":_local_json("version",args.port)["version"],"model_manifest":PINNED_DIGEST,
                  "voice":"pinned Claude CPU 2 threads, regional phoneme layer","target_input_seconds":len(audio)/16000,
                  "recognized":review["original"],"confirmed_text":confirmed,"explicit_confirmation":True,"answer":result["text"],
                  "first_audio_prepared_ms":round((audio_ready-spoken_complete)*1000,3),
                  "transcription_to_review_ms":round((first_review-spoken_complete)*1000,3),
                  "review_to_text_ms":round((text_ready-first_review)*1000,3),
                  "text_ready_to_audio_ms":round((audio_ready-text_ready)*1000,3),
                  "asr_load_ms":round((asr_ready-validated)*1000,3),"voice_and_fixture_load_ms":round((voice_ready-asr_ready)*1000,3),
                  "pipeline":session.pipeline_timings,"model_metrics":model.last_metrics}
            args.output.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
        finally:
            session.close()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,required=True)
    p.add_argument("--whisper",type=Path,required=True)
    p.add_argument("--voice-assets",type=Path,required=True)
    p.add_argument("--question-form",action="store_true")
    p.add_argument("input",type=Path)
    p.add_argument("output",type=Path)
    run(p.parse_args())
