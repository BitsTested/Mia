"""One real early interruption and immediate cross-profile recovery, with no saved transcripts."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
from urllib.request import build_opener, ProxyHandler, Request

from compare import TAG, PIN


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--isolated-port", type=int, required=True)
    a = cli.parse_args()
    if a.isolated_port == 11434:
        cli.error("Requires a separate test listener")
    sys.path.insert(0, str(a.source.resolve()))
    from mia_mind import LocalModel
    from mia_desktop_session import DesktopSession
    http = build_opener(ProxyHandler({}))

    def api(path, payload=None):
        url = f"http://127.0.0.1:{a.isolated_port}/api/{path}"
        with http.open(Request(url, json.dumps(payload).encode() if payload else None,
                               {"Content-Type":"application/json"}), timeout=45) as r:
            return json.load(r)

    assert api("version")["version"] == "0.15.6" and not api("ps")["models"]
    assert [(m["name"],m["digest"]) for m in api("tags")["models"]] == [(TAG,PIN)]
    model = LocalModel(TAG, stream=True, ordinary_prompt=True, api_port=a.isolated_port,
                       context_size=2048, cpu_threads=2, gpu_layers=0, num_batch=512)
    cancelled = threading.Event()
    model.cancel_event = cancelled
    model.answer_cancelled = cancelled.is_set
    report = dict(model=TAG, digest=PIN, runtime="0.15.6", scope="two CPU threads, no audio")
    starts = []
    sent = []
    connect = model._connect

    def inspect(request, timeout):
        sent.append(request.data)
        return connect(request, timeout)

    def stop(text):
        if len(text) >= 12:
            starts.append(time.perf_counter())
            cancelled.set()

    model.on_text = stop
    model._connect = inspect
    quiet = lambda *_: None
    with tempfile.TemporaryDirectory() as d, closing(DesktopSession(
            Path(d)/"test.db",model=model,speech=object())) as session:
        session.configure("en", False, None)
        session.respond("Explain why penguins have feathers.", quiet)
        report.update(cancel_to_return_ms=round(1000*(time.perf_counter()-starts[0]),3),
                      outcome=model.last_transport_failure, interrupted_turns_retained=len(session.mind.session_turns),
                      cancelled_dispatches=len(sent), audio_entries=len(session.audio_cache))
        assert report["outcome"] == "cancelled" and len(sent) == 1 and not session.mind.session_turns
        assert not session.audio_cache
        cancelled.clear()
        events = []
        model.on_text = events.append
        session.create_profile("Second")
        session.configure("es",False,None)
        start = time.perf_counter()
        question = "¿Para qué sirve un paraguas?"
        result = session.respond(question,quiet)
        report.update(recovery_prompt=question, recovery_text=result["text"],
                      recovery_s=round(time.perf_counter()-start,3), recovery_outcome=session.mind.turn_outcome,
                      before_validation_events=len(events), second_profile_turns=len(session.mind.session_turns),
                      total_dispatches=len(sent))
        a.output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
        assert not events and len(sent)==2 and b"penguin" not in sent[1].lower()
        assert "pingüino" not in result["text"].casefold()
        assert report["recovery_outcome"] == "generated_unverified" and report["second_profile_turns"]==1
    api("generate", dict(model=TAG,keep_alive=0))


if __name__ == "__main__":
    main()
