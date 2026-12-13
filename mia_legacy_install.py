"""Dependency preflight in a separately verified legacy bootstrap payload."""
import json
from pathlib import Path
import sys
from threading import Event, Thread

from mia_installation import prepare
from mia_maintenance import verify_git_tree
from mia_release import SHA_RE


def main():
    mode, file = sys.argv[1:]
    if mode != "prepare":
        raise ValueError("Unsupported legacy preparation operation.")
    app = Path(__file__).resolve().parent
    request = Path(file)
    with request.open("rb") as source:
        data = json.load(source)
    release = data["release"]
    if not SHA_RE.fullmatch(release["projection_commit"]):
        raise ValueError("Invalid projection identity.")
    verify_git_tree(app, data["modes"], release["projection_tree"])
    cancel, finished = Event(), Event()
    def watch_cancel():
        while not finished.wait(.2):
            if request.with_suffix(".cancel").is_file():
                cancel.set()
                return
    watcher = Thread(target=watch_cancel)
    watcher.start()
    try:
        prepare(app, release["projection_commit"],
                lambda *progress: print("MIA_PROGRESS " + json.dumps(progress, ensure_ascii=True), flush=True), cancel)
    finally:
        finished.set()
        watcher.join()


if __name__ == "__main__":
    main()
