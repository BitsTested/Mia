"""Linux engineering only. Compare resident ASR with a discard/reload experiment.

Run from the repository root with the same arguments as spoken_groups.py except
the last path must be a new directory. Requires a fresh interpreter per arm.
Sample simultaneous resident memory rather than adding independent high-water marks.
"""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time
import os
from threading import Event, Thread


def measure(pid):
    try:
        rows = Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines()
        fields = {line.split()[0]: int(line.split()[1]) for line in rows if
                  line.startswith(("Pss:", "Pss_Anon:", "Pss_File:", "Rss:"))}
        if len(fields) == 4:
            return [fields[k] for k in ("Rss:", "Pss:", "Pss_Anon:", "Pss_File:")]
    except (FileNotFoundError, ProcessLookupError):
        pass


def sample(stop, current, result):
    peaks = {}
    start = time.monotonic()
    samples = 0
    active = 0
    while not stop.is_set():
        rows = {}
        pairs = [("driver",os.getpid())]
        if current:
            session = current[0]
            for label, child in (("server",session.model.proc), ("voice",session.voice_renderer.process)):
                if child is not None:
                    pairs.append((label,child.pid))
        for name, pid in pairs:
            data = measure(pid)
            if data:
                rows[name] = data
        if rows:
            totals = [sum(v[i] for v in rows.values()) for i in range(4)]
            samples += 1
            active += int(len(rows) == 3)
            for i, metric in enumerate(("rss", "pss", "anon_pss")):
                if metric not in peaks or peaks[metric]["total"][i] < totals[i]:
                    peaks[metric] = dict(total=totals, components=rows, at_s=time.monotonic()-start)
        time.sleep(.1)
    report = dict(samples=samples, three_process_samples=active,
                  columns=["RSS KiB","PSS KiB","PSS anon KiB","PSS file KiB"], peaks=peaks)
    result.write_text(json.dumps(report, indent=2)+"\n")


def experiment(args):
    import gc
    from unittest.mock import patch
    import spoken_groups as probe
    # Keep PCM identity checks intact for all six. Only two turns enter the experiment.
    stop = Event()
    current = []
    record = args.output/(args.arm+".json")
    monitor = Thread(target=sample,args=(stop,current,record),daemon=True)
    original = probe.turn
    def measured(session, reference, audio, engine, row):
        current[:] = [session]
        asr = session.speech
        begin = time.monotonic()
        if asr.model is None:
            snapshot = next(args.whisper.glob("models*/snapshots/" + probe.PIN))
            asr.model = probe.WhisperModel(str(snapshot), device="cpu", compute_type="int8",
                                           cpu_threads=1, local_files_only=True)
        row["reload_s"] = time.monotonic()-begin
        confirm = session.confirm
        def reviewed(*a, **kw):
            if args.arm == "discard":
                asr.model = None
                gc.collect()
            return confirm(*a, **kw)
        with patch.object(session, "confirm", side_effect=reviewed):
            original(session, reference, audio, engine, row)
        row["total_with_reload_s"] = time.monotonic()-begin

    monitor.start()
    try:
        with patch.object(probe, "turn", measured):
            probe.run(args.binary, args.store, args.whisper, args.voices, args.output/(args.arm+".jsonl"),
                      diagnostic_pair=True)
    finally:
        stop.set()
        monitor.join()
    assert json.loads(record.read_bytes())["three_process_samples"] > 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("binary", "store", "whisper", "voices", "output"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--arm", choices=["resident", "discard"])
    args = parser.parse_args()
    if args.arm:
        experiment(args)
    else:
        args.output.mkdir()
        for mode in ("resident", "discard"):
            subprocess.run([sys.executable, __file__, *sys.argv[1:], "--arm", mode], check=True)
