"""Hosted bilingual recognition and response preparation on isolated inputs."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"qa"/"1ef7"))
from asr import SHA, errors, read_signal, words
from faster_whisper import WhisperModel
from mia_acceleration import installed_digest
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel
import mia_neural_voice as voice
from mia_runtime import _local_json, model_allocation
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
from mia_speech_rate import faster_wav
from mia_voice import LocalSpeech

CASES={
    "en":"Why do some rooms sound louder than others?",
    "es":"¿Por qué se forman gotas por fuera de un vaso con hielo?",
}


def flite(text, folder):
    # Use a text file so punctuation remains data in the local FFmpeg filter.
    script=folder/"synthetic.txt"
    script.write_text(text,encoding="utf-8")
    output=folder/"synthetic.wav"
    subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",
        f"flite=textfile={script}:voice=slt","-ac","1","-ar","22050",str(output)],check=True)
    return output.read_bytes()


def run(args):
    model_file=args.whisper/"model.bin"
    with model_file.open("rb") as f:
        if file_digest(f,"sha256").hexdigest()!=SHA:
            raise ValueError("Unexpected speech recognition model.")
    if installed_digest(_local_json("tags",args.port))!=PINNED_DIGEST or _local_json("version",args.port)["version"]!="0.15.6":
        raise ValueError("Unexpected conversation runtime or model.")
    voice.BASE=args.voice_assets
    if not all(voice.asset_matches(voice.BASE/name,name) for name,_ in voice.ASSETS["Claude"]):
        raise ValueError("Unexpected Claude files.")
    args.output.mkdir(parents=True,exist_ok=True)
    def save():
        (args.output/"speech.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    report={"asr_model_sha256":SHA,"conversation_manifest":PINNED_DIGEST,"runtime":"0.15.6",
            "claude_voice":"Pinned es-MX base with MIA regional pronunciation; speaker authenticity unverified",
            "english_voice":"Flite synthetic QA voice; Dora playback is separate prior evidence",
            "recognition":[],"pipeline":[]}
    t=perf_counter()
    engines={"Claude":voice.load_engine("Claude")}
    report["claude_load_ms"]=round((perf_counter()-t)*1000,3)
    with TemporaryDirectory() as temp:
        folder=Path(temp)
        audio={}
        for lang,text in CASES.items():
            wave=flite(text,folder) if lang=="en" else voice.synthesize(text,"Claude",lang,engines,regional=True)
            path=folder/f"{lang}.wav"
            path.write_bytes(wave)
            audio[lang]=read_signal(path)
        examples=[(lang,text,audio[lang],lang,"synthetic") for lang,text in CASES.items()]
        licensed=json.loads((args.corpus/"texts.json").read_text())
        for key,text in licensed.items():
            examples.append((key,text,read_signal(args.corpus/f"{key}.wav"),"es","OpenSLR 75 es-VE CC BY-SA 4.0"))
        for threads in (4,2):
            speech=LocalSpeech()
            t=perf_counter()
            speech.model=WhisperModel(str(args.whisper),device="cpu",compute_type="int8",
                                     cpu_threads=threads,local_files_only=True)
            report[f"recognizer_{threads}_load_ms"]=round((perf_counter()-t)*1000,3)
            for key,text,signal,lang,source in examples:
                t=perf_counter()
                result=speech.transcribe(signal,lang)
                report["recognition"].append({"id":key,"source":source,"threads":threads,"language":lang,
                    "expected":text,"recognized":result.text,"reference_words":len(words(text)),
                    "errors":errors(words(text),words(result.text)),
                    "elapsed_ms":round((perf_counter()-t)*1000,3),**speech.last_decode_metrics})
            save()
            for lang,reference in CASES.items():
                speech.record=lambda *_args,**_kwargs:audio[lang]
                local=LocalModel(PINNED_TAG,api_port=args.port,cpu_threads=2,gpu_layers=0,
                                 stream=True,standalone_prompt=True)
                with TemporaryDirectory() as profile:
                    session=DesktopSession(Path(profile)/"synthetic.sqlite3",model=local,speech=speech)
                    try:
                        session.configure(lang,True,None)
                        resident=model_allocation(PINNED_TAG,_local_json("ps",args.port))
                        t=perf_counter()
                        review=session.listen(lambda _status:None)
                        reviewed=perf_counter()
                        text=review.get("question_option") or review["original"]
                        reply=session.confirm(text,lambda _status:None)
                        complete=perf_counter()
                        wave=(flite(reply["text"],folder) if lang=="en" else
                              voice.synthesize(reply["text"],"Claude",lang,engines,regional=True))
                        cues=voice.wave_visemes(wave)
                        ready=perf_counter()
                        assert cues
                        assert local.answer_calls==1
                        playback_ms={}
                        for rate in (1.0,1.5,2.0):
                            started=perf_counter()
                            adjusted=faster_wav(wave,rate)
                            curve=voice.wave_visemes(adjusted)
                            assert curve
                            playback_ms[str(rate)]=round((perf_counter()-started)*1000,3)
                        report["pipeline"].append({"language":lang,"asr_threads":threads,
                            "expected":reference,"recognized":review["original"],"confirmed":text,
                            "answer":reply["text"],"outcome":session.mind.turn_outcome,
                            "resident_before":resident,"calls":local.answer_calls,
                            "capture_boundary_to_review_ms":round((reviewed-t)*1000,3),
                            "review_to_committed_text_ms":round((complete-reviewed)*1000,3),
                            "text_to_audio_and_cues_ms":round((ready-complete)*1000,3),
                            "capture_boundary_to_ready_ms":round((ready-t)*1000,3),
                            "post_synthesis_rate_and_visemes_ms":playback_ms,"model_metrics":local.last_metrics,
                            "pipeline_metrics":session.pipeline_timings})
                        sample=args.output/f"{lang}-reply.flac"
                        subprocess.run(["ffmpeg","-v","error","-y","-i","pipe:0",str(sample)],input=wave,check=True)
                        save()
                    finally:
                        session.close()
            del speech


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("whisper","voice-assets","corpus","output"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    parser.add_argument("--port",type=int,default=11597)
    run(parser.parse_args())
