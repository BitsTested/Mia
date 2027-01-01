"""Serial 0.9.7/0.9.8 controls on one disposable Windows machine, no live audio."""
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.request import urlopen
import wave
from zipfile import ZipFile

OLD = "706f065242d0b6b0df25dc893f1983d2511f331a"
SHA = "30c308db162b39b479f90b847327bc31cd74798f8fe12440c5e691c18a01c684"
QUESTIONS = ["Hi, how are you?", "I, how are you doing?", "Give me one simple idea for a rainy afternoon.",
             "¿Cómo estás hoy?", "¿Por qué cambia de color el cielo al atardecer? Una frase.",
             "Name a small instrument I could learn on a trip."]


def compare(app, report):
    from mia_rc_migrate import active
    paths = active(app)
    assert paths
    with urlopen("https://github.com/BitsTested/Mia/releases/download/v0.9.7/application.zip",timeout=90) as r:
        raw = r.read(24000000)
    assert sha256(raw).hexdigest()==SHA
    with ZipFile(BytesIO(raw)) as archive:
        archive.extractall(app.parent)
    for number, root in (("097",app.parent/("Mia-"+OLD)),("098",app)):
        result = app.parent/("matched-"+number+".json")
        subprocess.run([sys.executable, "-I", "-B", Path(__file__).resolve(), paths.binary,
                        paths.model, result], check=True, timeout=320, cwd=root)
        report("matched-"+number, **json.loads(result.read_text(encoding="utf8")))


def measure(binary, weights, output):
    sys.path.insert(0,str(Path.cwd()))
    from mia_desktop_session import DesktopSession
    from mia_rc_native import NativeModel
    from mia_neural_voice import prepare_neural
    from mia_voice import _microphone_16k
    import numpy as np
    os.environ["HF_HUB_OFFLINE"]="1"
    def offline(event, args):
        if event=="socket.connect" and isinstance(args[1],tuple) and args[1][0] not in ("127.0.0.1","::1"):
            raise PermissionError("External socket")
    sys.addaudithook(offline)
    record = dict(version=Path("MIA-VERSION.txt").read_text().strip(), turns=[], speech=[], audible_s=None)
    with TemporaryDirectory() as root, closing(NativeModel(binary,weights)) as model, closing(
            DesktopSession(Path(root)/"mind.sqlite3", model,review_first=True)) as s:
        start=perf_counter()
        assert model.ensure_ready()=="ready"
        record["initialize_s"]=perf_counter()-start
        for text in QUESTIONS:
            before=model.diagnostics()["requests"]
            t=perf_counter()
            reply=s.respond(text,lambda *_:None)
            seconds=perf_counter()-t
            calls=model.diagnostics()["requests"]-before
            record["turns"].append(dict(text=text,answer=reply["text"],requests=calls,seconds=seconds,
                failure=reply.get("inference_failure"),first_text_s=model.last_metrics.get("http_first_text_seconds") if calls else None))
        record["starts"]=model.diagnostics()["starts"]
        assert record["starts"]==1
        for lang,text in (("en","Hi, how are you doing?"),("es","¿Cómo te llamas?"),
                          ("en","What time is it?"),("es","¿Qué día es hoy?")):
            t=perf_counter()
            prep=prepare_neural(text,"Dora",lang,renderer=s.voice_renderer,regional=True)
            synth=perf_counter()-t
            assert prep and prep["cues"]
            with wave.open(BytesIO(prep["audio"])) as wav:
                assert wav.getsampwidth()==2 and wav.getnchannels()==1
                pcm=_microphone_16k(np.frombuffer(wav.readframes(wav.getnframes()),dtype="<i2").astype("float32")/32768,wav.getframerate())
            s.speech.record=lambda *args,**kwargs:pcm
            t=perf_counter()
            reviewed=s.listen(lambda *_:None)
            elapsed=perf_counter()-t
            assert s.pending
            record["speech"].append(dict(reference=text,language=lang,review=reviewed,ready_s=elapsed,
                wav_sha256=sha256(prep["audio"]).hexdigest(),synthesis_s=synth,timing=s.pipeline_timings))
            s.discard()
        output.write_text(json.dumps(record,indent=2,ensure_ascii=False),encoding="utf8")


if __name__=="__main__":
    assert sys.platform=="win32" and os.environ["RUNNER_ENVIRONMENT"]=="github-hosted"
    measure(*map(Path,sys.argv[1:]))
