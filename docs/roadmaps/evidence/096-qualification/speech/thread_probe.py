"""Check whether the desktop automatic thread count changes recognition on identical inputs."""
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from recognition_probe import bank, lab, ve
from mia_voice import recognition_cpu_threads


def run(base,audio,control,output):
    sys.addaudithook(ve.offline)
    path=next(base.glob("models*/snapshots/"+lab.PIN))
    header,*rows=map(json.loads,control.read_text().splitlines())
    assert header["model"]==ve.digest(path/"model.bin")==lab.SHA
    samples=list(bank(audio))
    threads=recognition_cpu_threads()
    start=perf_counter()
    model=lab.WhisperModel(str(path),device="cpu",compute_type="int8",cpu_threads=threads,local_files_only=True)
    load=perf_counter()-start
    with ExitStack() as stack:
        out=stack.enter_context(output.open("x",encoding="utf8"))
        print(json.dumps(dict(model=lab.SHA,cpu_threads=threads,load_s=load,
                              control_sha256=ve.digest(control),script_sha256=ve.digest(Path(__file__)))),
              file=out,flush=True)
        sessions={}
        for mode in ("en","auto","es"):
            temp=stack.enter_context(TemporaryDirectory())
            speech=lab.LocalSpeech()
            speech.model=model
            backend=lab.NoInference()
            backend.native_rc=True
            s=lab.DesktopSession(Path(temp)/"qa.sqlite3",model=backend,speech=speech,review_first=True)
            stack.callback(s.close)
            if mode!="en":
                s.configure(mode,False,None)
            assert s.preferences()["language"]==mode
            sessions[mode]=s
        for i,(mode,kind,text,pcm,source) in enumerate(samples,1):
            if kind in ("mixed","noise_only","silence"):
                mode="auto"
            original=next(row for row in rows if row["id"]==i and row["mode"]==mode)
            digest=sha256(pcm.tobytes()).hexdigest()
            assert digest==original["pcm_sha256"]
            r=lab.review(sessions[mode],text,pcm)
            assert digest==sha256(pcm.tobytes()).hexdigest()
            r.update(id=i,mode=mode,group=kind,pcm_sha256=digest,driver_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            print(json.dumps(r,ensure_ascii=False),file=out,flush=True)
            print(i,mode,r["errors"],round(r["seconds"],3),flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
