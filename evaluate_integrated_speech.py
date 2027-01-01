"""Use the preserved strict grader, without importing any 4C candidate code.
Adapter changes only API shape; both arms call actual production Base transcribe.
"""
import hashlib,importlib.util,json,sys
from pathlib import Path
from huggingface_hub import snapshot_download
from mia_voice import LocalSpeech,MODEL_NAME,MODEL_CACHE
from evaluate_voice import reject_network
PIN="ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"
SHA="d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9"
def prepare():
    root=Path(snapshot_download(repo_id="Systran/faster-whisper-base",revision=PIN,cache_dir=str(MODEL_CACHE)))
    assert root.name==PIN and hashlib.sha256((root/"model.bin").read_bytes()).hexdigest()==SHA
    print(json.dumps({"pinned_base":PIN,"sha256":SHA}),flush=True)
def strict():
    assert MODEL_NAME=="base"
    source=Path(__file__).parent/"qa"/"4c"/"evaluate_bilingual_speech.py"
    spec=importlib.util.spec_from_file_location("frozen_4c_grader",source)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    class Adapter:
        def __init__(self,model_name,experimental_adaptive=False):
            assert model_name==MODEL_NAME and not experimental_adaptive
            self.speech=LocalSpeech(model_name);self.last_recognition={}
        def load(self,download=False):
            assert not download
            from faster_whisper import WhisperModel
            root=Path(snapshot_download(repo_id="Systran/faster-whisper-base",revision=PIN,cache_dir=str(MODEL_CACHE),local_files_only=True))
            assert hashlib.sha256((root/"model.bin").read_bytes()).hexdigest()==SHA
            self.speech.model=WhisperModel(str(root),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
        def _decode(self,signal,language):
            return self.speech.transcribe(signal,language),None,0
        def transcribe(self,signal,language):
            self.last_recognition={"decodes":1,"route":"unchanged_production_base"}
            return self.speech.transcribe(signal,language)
    mod.LocalSpeech=Adapter
    print(json.dumps({"grader_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"adapter":"production Base only; no candidate source or grading change"}),flush=True)
    return mod.main(MODEL_NAME,False)
if __name__=="__main__":
    if sys.argv[1]=="prepare":prepare()
    elif sys.argv[1]=="strict":raise SystemExit(strict())
    else:raise ValueError("Choose prepare or strict")
