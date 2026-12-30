"""Single-factor diagnostic on a synthetic session. Never loaded by the application."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from qa.rc096.examine import DesktopSession, NativeModel, query, verify
from qa.rc096.replay_session import BANK


def run(binary, store, out):
    """Compare against original turns, keeping reported facts and the same truncated history.

    Feed the original prior responses back into the test even after a variant
    changes an answer, so the following comparison is on equivalent premises.
    """
    from io import BytesIO
    model = NativeModel(binary,verify(store))
    actual = model._connect
    cases, = json.loads((BANK / "session.json").read_bytes())
    original = list(map(json.loads,(BANK / "session/attempts.jsonl").read_text(encoding="utf8").splitlines()))
    jobs = [4,5,6,8,9]
    assert len(original) == len(cases) == 10
    @contextmanager
    def omit(request, timeout):
        payload = json.loads(request.data)
        user = payload["messages"][-1]
        start, blob = user["content"].split("\n", 1)
        assert start=="Local reference data (JSON):"
        data, tail = blob.split("\n\n",1)
        record = json.loads(data)
        for event in record["context"]["recent_session_turns"]:
            if event.get("status") == "unverified":
                event.pop("mia")
                event.pop("status")
        body = json.dumps(record,ensure_ascii=False,separators=(",",":"))
        user["content"] = start + "\n" + body + "\n\n" + tail
        request.data = json.dumps(payload).encode()
        with actual(request, timeout) as stream:
            yield stream

    try:
        assert model.ensure_ready()=="ready"
        with TemporaryDirectory() as home, out.open("x",encoding="utf8") as sink:
            for pos in jobs:
                session = DesktopSession(Path(home)/(str(pos)+".db"),model=model,review_first=True)
                try:
                    for item, old in zip(cases[:pos],original[:pos]):
                        frame = dict(message=dict(content=old["raw"]),done=True,done_reason="stop")
                        model._connect = lambda *a, **kw: BytesIO(json.dumps(frame).encode()+b"\n")
                        replay = session.respond(item["question"],lambda *_: None)
                        assert old["output"] == replay["text"]
                    model._connect = omit
                    result = query(session, cases[pos])
                    result.update(variant="omit unverified assistant pairs", pretransform_bytes=
                                  result["metrics"].pop("prompt_content_bytes"),server=model.diagnostics())
                    assert result["pretransform_bytes"]==original[pos]["metrics"]["prompt_content_bytes"]
                    print(json.dumps(result,ensure_ascii=False),file=sink,flush=True)
                    print(result["id"],result["elapsed_s"],result["turn"],flush=True)
                finally:
                    session.close()
    finally:
        model.close()


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    for key in ("binary", "store", "out"):
        p.add_argument(key,type=Path)
    run(**vars(p.parse_args()))
