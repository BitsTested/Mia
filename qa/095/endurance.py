"""Offline desktop-session soak. Synthetic speech and transport only.

Use a projected 0.9.5 source directory. Measures retained state and real SQLite
recall, never generation speed. No connection to an installed engine or profile.
"""
import argparse
from contextlib import closing
import gc
import json
from pathlib import Path
import sys
import tempfile
import threading
from time import perf_counter
import tracemalloc


def offline(event, args):
    if event == "socket.connect":
        raise AssertionError("Unexpected network access during local exercise")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    a = cli.parse_args()
    sys.path.insert(0, str(a.source.resolve()))
    from mia_context import SESSION_LIMIT
    from mia_desktop_session import DesktopSession
    from mia_mind import DEFAULT_MODEL, LocalModel
    from mia_voice import Transcript

    class Fixture:
        model = True

        def record(self, *args, **kwargs):
            return object()

        def transcribe(self, audio, language):
            return Transcript("Who am I?" if language == "en" else "¿Quién soy?", language, 1.0)

    quiet = lambda text: None
    counts = dict(reopens=0, listens=0, invalidated=0, discarded=0, mock_dispatches=0,
                  memory_dispatches=0, maximum_retained=0, session_limit=SESSION_LIMIT)
    results = dict(scope="isolated offline profile and lifecycle exercise, synthetic mic and transport",
                   counts=counts, checkpoints=[], recall_ms=[])
    sys.addaudithook(offline)

    def mock_response(request, timeout, limit):
        counts["mock_dispatches"] += 1
        return b'{"message":{"content":"A temporary reply."},"done_reason":"stop"}'

    def measure(label):
        gc.collect()
        sample = dict(checkpoint=label, python_live_bytes=tracemalloc.get_traced_memory()[0],
                      python_threads=threading.active_count())
        if Path("/proc/self/fd").exists():
            sample.update(descriptors=len(list(Path("/proc/self/fd").iterdir())))
        results["checkpoints"].append(sample)

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "test.db"

        def session():
            model = LocalModel(DEFAULT_MODEL, ordinary_prompt=True)
            model._read_chat = mock_response
            return DesktopSession(path, model=model, speech=Fixture())

        names = ["Tara P. Elm", "Rudy B. Birch"]
        with closing(session()) as seed:
            seed.respond(f"Remember that my full name is {names[0]}.", quiet)
            keys = ["owner", seed.create_profile("Other")["active"]]
            seed.respond(f"Remember that my full name is {names[1]}.", quiet)
        tracemalloc.start()
        for cycle in range(12):
            with closing(session()) as ui:
                counts["reopens"] += 1
                for side in (0, 1):
                    ui.switch_profile(keys[side])
                    assert ui.pending is None and not ui.mind.session_turns and not ui.audio_cache
                    for index in range(12):
                        ui.configure(("en", "es")[index % 2], False, None)
                        heard = ui.listen(quiet)
                        counts["listens"] += 1
                        if index == 11:
                            break  # intentionally leave a pending transcript during switch
                        if index % 4 == 0:
                            ui.discard()
                            counts["discarded"] += 1
                            assert ui.pending is None
                            continue
                        before = counts["mock_dispatches"]
                        start = perf_counter()
                        text = ui.confirm(heard["suggestion"], quiet)["text"]
                        results["recall_ms"].append(round(1000 * (perf_counter()-start), 3))
                        counts["memory_dispatches"] += counts["mock_dispatches"] - before
                        assert names[side] in text and names[1-side] not in text and ui.pending is None
                    ui.switch_profile(keys[1-side])
                    try:
                        ui.confirm(heard["suggestion"], quiet)
                    except ValueError:
                        assert ui.pending is None
                        counts["invalidated"] += 1
                    else:
                        raise AssertionError("Stale transcript crossed profiles")
                    ui.configure("en", False, None)
                    for index in range(32):
                        before = counts["mock_dispatches"]
                        ui.respond(f"Why does a leaf spin in the wind? Example {index}.", quiet)
                        assert counts["mock_dispatches"] == before + 1
                        length = len(ui.mind.session_turns)
                        counts["maximum_retained"] = max(counts["maximum_retained"], length)
                        assert length <= SESSION_LIMIT
            del ui
            measure(cycle + 1)
            a.output.write_text(json.dumps(results, indent=2) + "\n")
    assert not counts["memory_dispatches"]
    print(counts)


if __name__ == "__main__":
    main()
