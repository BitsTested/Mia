"""Offline replay and scoring for reviewed Whisper drafts. See README for inputs."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "1ef7"))
import asr


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def summarize(paths):
    records = rows(paths[0])
    keys = [(r["id"], r["pcm_sha256"], r["ref"]) for r in records]
    assert len(keys) == len(set(keys)) == 31
    for path in paths:
        data = rows(path)
        assert [(r["id"], r["pcm_sha256"], r["ref"]) for r in data] == keys
        for group in ("en", "es", "mixed", "paired"):
            subset = [r for r in data if r["group"] == group]
            counts = []
            for record in subset:
                ref = asr.words(record["ref"].replace("_letter", ""))
                heard = asr.words(record["result"]["suggestion"])
                counts.append((asr.errors(ref, heard), len(ref)))
            print(path.name, group, "exact", sum(e == 0 for e, n in counts), "/", len(counts),
                  "word errors", sum(e for e, n in counts), "/", sum(n for e, n in counts),
                  "median seconds", round(median(r["seconds"] for r in subset), 3),
                  "rejected", sum(not r["pending"] for r in subset))


# CHAT annotation boundaries in milliseconds. Include 150 ms padding on both sides.
ENDS = [168967, 196042, 4708, 422705, 68026, 119382, 31932, 115654, 316719, 795342]


def samples(folder):
    import numpy as np
    ends = iter(ENDS)
    for row in rows(HERE / "097.jsonl"):
        clip = row["id"]
        if row["group"] == "mixed":
            source, start = clip.split("_")
            end = next(ends)
            signal = subprocess.run(["ffmpeg", "-v", "error", "-i", str(folder / (source + ".mp3")),
                                     "-ss", str((int(start)-150)/1000), "-t", str((end-int(start)+300)/1000),
                                     "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                                    capture_output=True, check=True, timeout=30)
            pcm = np.frombuffer(signal.stdout, dtype="<f4")
        else:
            parts = [asr.read_signal(folder / (name + (".wav" if name.startswith("vef") else ".flac")))
                     for name in clip.split("+")]
            if len(parts) == 2:
                parts.insert(1, np.zeros(11200, dtype=np.float32))
            pcm = np.concatenate(parts)
        assert sha256(pcm.tobytes()).hexdigest() == row["pcm_sha256"], clip
        yield row, pcm


def replay(app, folder, model):
    sys.path.insert(0, str(app.resolve()))
    from mia_desktop_session import DesktopSession
    from mia_voice import LocalSpeech
    assert sha256((model / "model.bin").read_bytes()).hexdigest() == asr.SHA
    speech = LocalSpeech()
    speech.model_name = str(model)
    speech.load(download=False)
    with TemporaryDirectory() as root, closing(DesktopSession(
            Path(root) / "mind.sqlite3", model=SimpleNamespace(native_rc=True, answer_calls=0),
            speech=speech, review_first=True)) as session:
        assert session.preferences()["language"] == "auto"
        for source, pcm in samples(folder):
            speech.record = lambda *args, **kw: pcm
            started = perf_counter()
            try:
                draft = session.listen(lambda *_: None)
            except ValueError as error:
                draft = dict(suggestion="", language="-", problem=str(error))
            elapsed = perf_counter() - started
            row = {k: source[k] for k in ("group", "id", "ref", "pcm_sha256")}
            row.update(result=draft, seconds=round(elapsed, 4), pending=session.pending is not None)
            print(json.dumps(row, ensure_ascii=False), flush=True)
            session.discard()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", nargs=3, type=Path, metavar=("APP", "AUDIO", "MODEL"))
    parser.add_argument("paths", nargs="*", type=Path)
    options = parser.parse_args()
    if options.replay:
        replay(*options.replay)
    else:
        summarize(options.paths or [HERE / "097.jsonl", HERE / "098.jsonl"])
