"""Compare released package requests offline. Use fresh synthetic profiles and one runner at a time."""
from contextlib import closing,contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import json
import sys

sys.path.append(str(Path(__file__).parent))
from windows_pair import QUESTIONS


def measure(app,binary,model):
    sys.path.insert(0,str(app))
    from mia_rc_native import NativeModel
    from mia_desktop_session import DesktopSession
    class Timed(NativeModel):
        @contextmanager
        def _http(self,path,deadline,body=None,**kw):
            if path=="/completion":
                self.payload_hash=sha256(body).hexdigest()
                self.sent=perf_counter()
            with super()._http(path,deadline,body,**kw) as response:
                yield response
            if path=="/completion":
                self.done=perf_counter()
    with TemporaryDirectory() as root, closing(Timed(binary,model)) as runner, closing(
            DesktopSession(Path(root)/"mind.sqlite3",runner,review_first=True)) as session:
        assert runner.ensure_ready()=="ready"
        for q in QUESTIONS:
            count=runner.diagnostics()["requests"]
            start=perf_counter()
            reply=session.respond(q,lambda *_:None)
            end=perf_counter()
            assert not reply["inference_failure"] and runner.diagnostics()["requests"]==count+1
            row=dict(app=app.name,question=q,answer=reply["text"],seconds=end-start,
                     before_completion_s=runner.sent-start,after_completion_s=end-runner.done,
                     transport_s=runner.done-runner.sent,request_sha256=runner.payload_hash,
                     first_text_s=runner.last_metrics.get("http_first_text_seconds"),
                     prompt=runner.last_metrics.get("prompt_eval_count"),tokens=runner.last_metrics.get("eval_count"))
            print(json.dumps(row,ensure_ascii=False),flush=True)


if __name__=="__main__":
    measure(*map(Path,sys.argv[1:]))
