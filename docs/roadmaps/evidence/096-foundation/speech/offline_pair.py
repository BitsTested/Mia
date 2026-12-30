"""Offline CPU recognition comparison. Use the project and pinned speech dependencies on PYTHONPATH."""
from pathlib import Path
import hashlib
import sys
import json
import resource
import tempfile
from time import perf_counter
from qa.rc096 import recognition as lab
from qa.rc096.spoken import CASES

# Systran/faster-whisper-small at 536b0662742c02347bc0e980a01041f333bce120
SMALL = {"config.json":"e5047537059bd8f182d9ca64c470201585015187",
         "model.bin":"3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
         "tokenizer.json":"7818adb6de9fa3064d3ff81226fdd675be1f6344",
         "vocabulary.txt":"c9074644d9d1205686f16d411564729461324b75"}


def run(tag, root, out):
    sys.addaudithook(lab.local)
    if tag=="base":
        folder=next(root.glob("models*/snapshots/"+lab.PIN))
        expected={"model.bin":lab.SHA}
    else:
        assert tag=="small"
        folder=root
        expected=SMALL
    for name,pin in expected.items():
        f=folder/name
        if len(pin)==64:
            with f.open("rb") as stream:
                assert hashlib.file_digest(stream,"sha256").hexdigest()==pin
        else:
            assert hashlib.sha1(f"blob {f.stat().st_size}\0".encode()+f.read_bytes()).hexdigest()==pin
    samples=[(lang,"conversation",q,lab.synth(q,lang,145)) for lang,q,_ in CASES]
    samples.extend(lab.cases())
    t0=perf_counter()
    model=lab.WhisperModel(str(folder),device="cpu",compute_type="int8",cpu_threads=1,local_files_only=True)
    init=perf_counter()-t0
    with tempfile.TemporaryDirectory() as home, out.open("x",encoding="utf8") as stream:
        speech=lab.LocalSpeech()
        speech.model=model
        session=lab.DesktopSession(Path(home)/"db",model=lab.NoInference(),speech=speech,review_first=True)
        try:
            session.configure("auto",False,None)
            for i,(source,kind,reference,pcm) in enumerate(samples):
                r=lab.review(session,reference,pcm)
                r.update(id=i+1,tag=tag,digest=expected["model.bin"],load_s=init,source=source,group=kind,
                         reference=reference,words=len(lab.words(reference)),
                         pcm_sha256=hashlib.sha256(pcm.tobytes()).hexdigest(),
                         peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
                print(json.dumps(r,ensure_ascii=False),file=stream,flush=True)
        finally:
            session.close()


if __name__=="__main__":
    run(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))
