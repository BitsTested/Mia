"""Compare two source trees by running this script with each as the argument.

Each run uses a new disposable profile, original desktop dispatch and SQLite,
with a fixed model stub for ordinary speech. No audio, network or real inference.
"""
from pathlib import Path
import json
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

PAIRS = (
    ("My name is Samantha Fern.", "Commit this to memory."),
    ("I own a wooden canoe.", "Remember this for next time."),
    ("I work in a bookstore.", "Don't forget this."),
    ("Me llamo Samantha Fern.", "No olvides esto."),
    ("I prefer pears.", "Hard memorize this."),
    ("I have two maps.", "Remember this."),
    ("I live near the beach.", "Memorize this."),
)


def measure(root):
    sys.path.insert(0, str(root.resolve()))
    from mia_desktop_session import DesktopSession
    from mia_rc_native import NativeModel

    model = NativeModel("fixture", "fixture")
    calls = 0

    def stub(*_):
        nonlocal calls
        calls += 1
        return "Just talking."

    model.answer = stub
    with TemporaryDirectory() as tmp:
        def run(path, operation):
            session = DesktopSession(Path(tmp)/path, model, speech=object())
            try:
                return operation(session)
            finally:
                session.close()

        def send(session, text):
            return session.respond(text, lambda *_: None)["text"]

        def verify(pair):
            def write(session):
                send(session, pair[0])
                return send(session, pair[1])
            reply = run("pairs.db", write)
            present = run("pairs.db", lambda s: bool(s.mind.db.execute(
                "SELECT 1 FROM memories WHERE text=?", (pair[0],)).fetchone()))
            return dict(command=pair[1], reply=reply, exact_after_restart=present)

        results = [verify(pair) for pair in PAIRS]
        run("perf.db", lambda s: [send(s, "Remember that my name is Samantha Fern."),
                                 send(s, "Remember that my favorite color is blue."),
                                 send(s, "Recuerda que mi bebida favorita es té.")])
        lookups = (("What is my favorite color?", "blue"), ("¿Cómo me llamo?", "Fern"),
                   ("¿Cuál es mi bebida favorita?", "té"))
        times = []
        before = calls

        def recall(session):
            for i in range(315):
                question, value = lookups[i % len(lookups)]
                start = perf_counter()
                answer = send(session, question)
                elapsed = (perf_counter() - start)*1000
                if value not in answer:
                    raise ValueError("Unexpected synthetic recall: "+answer)
                if i >= 15:
                    times.append(elapsed)

        run("perf.db", recall)
        model.close()
        return dict(version=(root/"MIA-VERSION.txt").read_text().strip(), model="stub",
                    saves=results, exact=sum(row["exact_after_restart"] for row in results),
                    direct_recalls=len(times), recall_model_calls=calls-before,
                    median_ms=round(median(times), 3), p95_ms=round(sorted(times)[284], 3))


if __name__ == "__main__":
    print(json.dumps(measure(Path(sys.argv[1])), ensure_ascii=False))
