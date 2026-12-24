"""Compare Linux RSS during two validation schedules, each in a fresh interpreter.

Supply absolute paths to the Linux server, pinned Ollama cache, offline Whisper
cache and a new JSON output. Only the historical host module differs. Both arms
use the current desktop, a synthetic DB and the same verified Linux assets.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Event, Thread

ROOT = Path(__file__).resolve().parents[2]
OLD = "e1ba9069ad8b577d63da3d035d6c121abe375468"
OLD_SHA = "183c42d82f8f282283b43bf54a79189daa1a5055f7b4937959614cee59a9342e"
PIN = "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"
ASR = "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9"
sys.path.insert(0, str(ROOT))
os.environ["HF_HUB_OFFLINE"] = "1"


def offline(event, args):
    if event == "socket.connect" and args[1][0] != "127.0.0.1":
        raise RuntimeError("Offline probe only")


def rss(pid):
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    except ProcessLookupError:
        pass
    except FileNotFoundError:
        pass
    return 0


def run(args):
    sys.addaudithook(offline)
    from qa.architecture.native_desktop import DIGEST, NATIVE, verify, sha
    from mia_rc_native import NativeModel
    import mia_voice
    import mia_rc_host as host
    base = next(args.whisper.glob("models*/snapshots/" + PIN))
    if sha(base / "model.bin") != ASR or sha(args.binary) != DIGEST[NATIVE]:
        raise ValueError("Unexpected speech model or server")
    model = NativeModel(args.binary, verify(args.store))
    # The Linux cache is a pinned snapshot without a Hugging Face main ref.
    speech = mia_voice.LocalSpeech()
    speech.model_name = str(base)
    mia_voice.LocalSpeech = lambda: speech
    module = vars(host)
    if args.arm == "before":
        source = subprocess.check_output(["git", "show", OLD + ":mia_rc_host.py"], cwd=ROOT)
        if hashlib.sha256(source).hexdigest() != OLD_SHA:
            raise ValueError("Unexpected historical host")
        module = {}
        exec(compile(source, "historical_host", "exec"), module)
    module["model_for"] = lambda _: model
    stop = Event()
    samples = []

    def sample():
        child = model.proc
        driver = rss("self")
        server = rss(child.pid) if child else 0
        samples.append(dict(driver=driver, server=server, total=driver+server,
                            whisper_loaded=speech.model is not None))

    def monitor():
        while not stop.wait(.01):
            sample()

    thread = Thread(target=monitor)
    thread.start()
    try:
        valid = module["validate"](None, Event(), lambda *_: None)
    finally:
        stop.set()
        thread.join()
        sample()
        model.close()
    stats = model.diagnostics()
    if not valid or stats["starts"] != 1 or stats["requests"] != 1 or stats["owned"]:
        raise RuntimeError("Unexpected validation outcome")
    print(json.dumps(dict(arm=args.arm, samples=len(samples), requests=stats["requests"],
                          peak_kib=max(samples, key=lambda row: row["total"]),
                          driver_peak_kib=max(row["driver"] for row in samples),
                          server_peak_kib=max(row["server"] for row in samples),
                          overlap_samples=sum(bool(row["server"] and row["whisper_loaded"])
                                              for row in samples),
                          server_sha256=DIGEST[NATIVE], gguf=model.gguf.name, whisper_sha256=ASR)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("binary", "store", "whisper", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--arm", choices=("before", "after"))
    args = parser.parse_args()
    if args.arm:
        run(args)
    else:
        report = dict(historical_host=OLD, sample_interval_ms=10,
                      source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                     for p in [*sorted(ROOT.glob("mia_*.py")), Path(__file__)]})
        for arm in ("before", "after"):
            data = subprocess.check_output([sys.executable, *sys.argv, "--arm", arm])
            report[arm] = json.loads(data)
            print(report[arm], flush=True)
        report["reduction_kib"] = (report["before"]["peak_kib"]["total"]
                                   - report["after"]["peak_kib"]["total"])
        with args.output.open("x") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
