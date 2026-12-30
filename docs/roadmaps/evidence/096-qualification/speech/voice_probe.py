"""Compare CPU thread budgets on the six previously accepted complete E4 answers.
No draft speech, networking, permanent preferences, or physical playback.
"""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
import mia_neural_voice as voice


def run(assets, output):
    from contextlib import closing
    import os
    import subprocess
    from tempfile import TemporaryDirectory
    from time import perf_counter
    from types import SimpleNamespace
    from unittest.mock import patch
    from qa.rc096 import spoken_groups as lab
    rows = Path("docs/roadmaps/evidence/096-foundation/speech/E4.jsonl")
    head, *cases = list(map(json.loads, rows.read_text().splitlines()))
    assert head["checkpoint"] == "493f9f6f3632d937153cecd8cf798eb996f3766b"
    assert len(cases) == 6
    assert all(not c["failure"] and not c["rejected"] and c["replayable"] and c["engine"] in ("Dora","Claude")
               for c in cases)
    sys.addaudithook(voice.prohibit_network)
    for name, files in voice.ASSETS.items():
        assert all(voice.asset_matches(assets/f, f) for f,_ in files)
    original_start = subprocess.Popen
    with output.open("x",encoding="utf8") as out:
        print(json.dumps(dict(input_sha256=sha256(rows.read_bytes()).hexdigest(),
              source={p.name:sha256(p.read_bytes()).hexdigest() for p in
                      [Path(__file__),Path(voice.__file__),Path(lab.__file__),Path('mia_desktop_session.py')]},
              versions={p:lab.version(p) for p in ("kokoro-onnx","piper-tts","onnxruntime","numpy")},
              limits={f:(Path("/sys/fs/cgroup")/f).read_text().strip() for f in ("cpu.max","memory.max")})),
              file=out,flush=True)
        for width in (2,1):
            starts=[]
            def worker(args, **opts):
                if args[1:3]==[str(voice.ROOT/"mia_neural_voice.py"),"serve"]:
                    args=[args[0],str(Path(__file__).resolve()),"worker",str(width),args[3]]
                    starts.append(width)
                return original_start(args, **opts)
            with TemporaryDirectory() as temp, patch.dict(os.environ, HOME=temp):
                voice.BASE = Path(temp)/".mia"/"neural-voice"
                voice.env_python().parent.mkdir(parents=True)
                voice.env_python().symlink_to(sys.executable)
                for name, files in voice.ASSETS.items():
                    for f, _ in files:
                        (voice.BASE/f).symlink_to((assets/f).resolve())
                    (voice.BASE/(name+".ready")).touch()
                with closing(lab.DesktopSession(Path(temp)/"test.db",model=SimpleNamespace(native_rc=True),
                                               review_first=True)) as session, patch.object(subprocess,"Popen",worker):
                    session.choose_voice("Dora",False,lambda _:None,regional=True)
                    for c in [*cases[:-1], cases[0], cases[-1]]:
                        engine=c["engine"]
                        if session.preferences()["voice"]!=engine:
                            session.choose_voice(engine,False,lambda _:None,regional=True)
                        session.audio_cache.clear()
                        session.voice_timings.clear()
                        reply=dict(text=c["answer"],speak=True,model_status="responded",language=c["language"],
                                   replayable=True,inference_failure=None)
                        r=dict(id=c["id"],threads=width,first_audible_s=None,playback_end_s=None)
                        t=perf_counter()
                        lab.prepare_speech(session,reply,engine,r,t,t)
                        assert not r.get("failure") and len(starts)==(2 if engine=="Claude" else 1)
                        r.update(starts=len(starts), readiness_ms=session.voice_timings[engine+"_readiness_check_ms"])
                        print(json.dumps(r,ensure_ascii=False),file=out,flush=True)
                        print(width,c["id"],round(r["first_ready_s"],3),round(r["waveform_ready_s"],3),flush=True)


if __name__=="__main__":
    if sys.argv[1]=="worker":
        voice.load_engine=partial(voice.load_engine, threads=int(sys.argv[2]))
        raise SystemExit(voice.serve_voice(sys.argv[3]))
    run(*map(Path, sys.argv[1:]))
